"""Scraping (requests + BeautifulSoup), nettoyage et base SQLite.

Le code de scraping et de nettoyage reprend celui du notebook, rangé dans des
fonctions pour que l'application Streamlit puisse l'appeler.
"""
import time
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd
from requests import Session
from bs4 import BeautifulSoup as bs

DATA_DIR = Path(__file__).parent / 'data'
DB_PATH = DATA_DIR / 'data_collection.db'

# table SQL -> CSV nettoyé qui sert à la remplir au premier lancement
SEEDS = {
    'books': 'books_clean.csv',
    'voitures_gaaraas': 'voitures_gaaraas_clean.csv',
}

session = Session()
session.headers.update({'User-Agent': 'Mozilla/5.0'})

BOOKS_BASE = 'https://books.toscrape.com/catalogue/'
GAARAAS_URL = 'https://www.gaaraas.com/fr/users/dakar-auto?page={}'
NOTES = {'One': 1, 'Two': 2, 'Three': 3, 'Four': 4, 'Five': 5}


# --------------------------------------------------------------------------
# Books to Scrape
# --------------------------------------------------------------------------
def scrape_books(nb_pages, on_progress=None):
    """Scrape les `nb_pages` premières pages (liste + page détail de chaque livre)."""
    lignes = []
    for i in range(1, nb_pages + 1):
        r = session.get(f'{BOOKS_BASE}page-{i}.html', timeout=20)
        if r.status_code != 200:          # au-delà de la dernière page (50)
            break
        soup_page = bs(r.content, 'html.parser')
        articles = soup_page.find_all('article', 'product_pod')
        nb_produits = len(articles)                       # V4
        for art in articles:
            try:
                lien = BOOKS_BASE + art.h3.a['href']
                soup_livre = bs(session.get(lien, timeout=20).content, 'html.parser')
                time.sleep(0.2)                           # politesse envers le serveur

                # tableau "Product Information" -> {libellé: valeur}
                table = {tr.th.text: tr.td.text
                         for tr in soup_livre.find('table', 'table-striped').find_all('tr')}
                desc = soup_livre.find('div', id='product_description')

                lignes.append({
                    'title': soup_livre.h1.text.strip(),                                     # V1
                    'price': table['Price (incl. tax)'],                                     # V2
                    'availability': table['Availability'],                                   # V3
                    'nb_produits_page': nb_produits,                                         # V4
                    'rating': soup_livre.find('p', 'star-rating')['class'][1],               # V5
                    'nb_reviews': table['Number of reviews'],                                # V6
                    'description': desc.find_next_sibling('p').text if desc else None,       # V7
                    'category': soup_livre.find('ul', 'breadcrumb').find_all('li')[2].text.strip(),  # V8
                    'tax': table['Tax'],                                                     # V9
                    'url': lien,
                })
            except Exception:
                continue
        if on_progress:
            on_progress(i, nb_pages)
    return pd.DataFrame(lignes)


def clean_books(df_brut):
    df = df_brut.copy()
    if df.empty:
        return df
    for col in ['price', 'tax']:
        df[col] = df[col].str.extract(r'(\d+\.?\d*)')[0].astype(float)
    df['rating'] = df['rating'].map(NOTES)
    df['nb_reviews'] = df['nb_reviews'].astype(int)
    df['stock'] = df['availability'].str.extract(r'(\d+)')[0].astype(float)
    df['en_stock'] = df['availability'].str.contains('In stock')
    df = df.drop(columns='availability')
    df = df.drop_duplicates().reset_index(drop=True)
    df['description'] = df['description'].fillna('Pas de description')
    return df


# --------------------------------------------------------------------------
# Gaaraas
# --------------------------------------------------------------------------
def scrape_gaaraas(nb_pages, on_progress=None):
    """Scrape les `nb_pages` premières pages. S'arrête si une page est vide."""
    lignes = []
    for i in range(1, nb_pages + 1):
        r = session.get(GAARAAS_URL.format(i), timeout=20)
        soup_page = bs(r.content, 'html.parser')
        time.sleep(0.2)
        conteneurs = soup_page.find_all('div', 'ad-specification')
        if not conteneurs:                # plus d'annonces : fin de la pagination
            break
        for c in conteneurs:
            try:
                lignes.append({
                    'titre': c.find('h4').text.strip(),
                    'prix': c.find('span', 'price').text.strip(),
                    'km': c.find('div', 'ad-vehicle-mileage').find('div', 'value').text.strip(),
                    'boite': c.find('div', 'transmission').find('span').text.strip(),
                    'region': c.find('div', 'location').text.strip(),
                })
            except Exception:
                continue
        if on_progress:
            on_progress(i, nb_pages)
    return pd.DataFrame(lignes)


def clean_gaaraas(df_brut):
    df = df_brut.copy()
    if df.empty:
        return df
    ex = df['titre'].str.extract(r'^(\d{4})\s+(\S+)\s*(.*)$')
    df['annee'] = pd.to_numeric(ex[0])
    df['marque'] = ex[1].str.title()
    df['modele'] = ex[2]
    df['prix'] = pd.to_numeric(df['prix'].str.replace(r'\D', '', regex=True), errors='coerce')
    df['km'] = pd.to_numeric(df['km'].str.replace(r'\D', '', regex=True), errors='coerce')
    df['age'] = date.today().year - df['annee']
    df = df.drop(columns='titre')
    df = df.drop_duplicates().reset_index(drop=True)

    # colonnes avec plus de 50 % de manquants : supprimées, sinon imputation
    pct = df.isna().mean() * 100
    df = df.drop(columns=pct[pct > 50].index)
    for col in df.columns:
        if df[col].isna().any():
            if pd.api.types.is_numeric_dtype(df[col]):
                df[col] = df[col].fillna(df[col].median())
            else:
                df[col] = df[col].fillna(df[col].mode()[0])
    for col in ['annee', 'age', 'prix', 'km']:      # l'imputation peut avoir créé des float
        if col in df.columns:
            df[col] = df[col].round().astype(int)
    return df


# --------------------------------------------------------------------------
# Base SQLite
# --------------------------------------------------------------------------
def init_db():
    """Crée les tables manquantes à partir des CSV nettoyés de data/."""
    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        for table, csv in SEEDS.items():
            existe = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
            if not existe and (DATA_DIR / csv).exists():
                pd.read_csv(DATA_DIR / csv).to_sql(table, conn, index=False)
    finally:
        conn.close()


def save_table(table, df, mode='append'):
    """Écrit `df` dans `table`. mode='append' fusionne avec l'existant sans doublons."""
    if table not in SEEDS:
        raise ValueError(f'Table inconnue : {table}')
    df = df.copy()
    for col in df.columns[df.dtypes == bool]:        # SQLite stocke les booléens en 0/1
        df[col] = df[col].astype(int)
    conn = sqlite3.connect(DB_PATH)
    try:
        if mode == 'append':
            try:
                ancien = pd.read_sql(f'SELECT * FROM {table}', conn)
            except Exception:
                ancien = pd.DataFrame()
            df = pd.concat([ancien, df], ignore_index=True).drop_duplicates().reset_index(drop=True)
        df.to_sql(table, conn, if_exists='replace', index=False)
    finally:
        conn.close()
    return len(df)


def read_table(table):
    if table not in SEEDS:
        raise ValueError(f'Table inconnue : {table}')
    conn = sqlite3.connect(DB_PATH)
    try:
        df = pd.read_sql(f'SELECT * FROM {table}', conn)
    except Exception:
        return pd.DataFrame()
    finally:
        conn.close()
    if 'en_stock' in df.columns:
        df['en_stock'] = df['en_stock'].astype(bool)
    return df


def run_query(sql):
    """Exécute une requête SELECT en lecture seule (la base est ouverte en mode ro)."""
    if not sql.strip().lower().startswith(('select', 'with')):
        raise ValueError('Seules les requêtes SELECT sont autorisées.')
    conn = sqlite3.connect(DB_PATH.as_uri() + '?mode=ro', uri=True)
    try:
        return pd.read_sql(sql, conn)
    finally:
        conn.close()
