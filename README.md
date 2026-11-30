# Projet Data Collection : Books to Scrape & Gaaraas

Application Streamlit pour scraper, stocker (SQLite), visualiser et évaluer les données.

## Structure
- `app.py` : l'application (4 onglets : Scraper, Données brutes no-code, Dashboard, Évaluation)
- `scraping.py` : scraping BeautifulSoup, nettoyage, base SQLite
- `data/*_clean.csv` : données nettoyées (scraping BeautifulSoup), servent à remplir la base au premier lancement
- `data/*_webscraper_brut.csv` : exports bruts de Web Scraper (no-code)
- `.streamlit/config.toml` : police serif
- `data/background.jpg` (optionnel) : image de fond ; sans elle, un dégradé turquoise est utilisé
- `data/data_collection.db` : base SQLite (tables `books` et `voitures_gaaraas`)

## Lancer en local
```
pip install -r requirements.txt
streamlit run app.py
```

## Déployer
Pousser le dossier sur GitHub, puis créer l'app sur share.streamlit.io avec `app.py` comme fichier principal.

## Avant de rendre
- Remplacer `data/books_clean.csv` et `data/voitures_gaaraas_clean.csv` par les fichiers issus du scraping complet, et supprimer `data/data_collection.db` (il sera recréé depuis les CSV).
- Renseigner `KOBO_URL` et `GFORM_URL` en haut de `app.py`.
