"""MY BEST DATA APP : scraping, données brutes no-code, dashboard, formulaires."""
import base64

import streamlit as st
import pandas as pd

import scraping as sc

# --------------------------------------------------------------------------
# À REMPLIR : liens des deux formulaires d'évaluation
# --------------------------------------------------------------------------
KOBO_URL = ''     # ex. 'https://ee.kobotoolbox.org/x/xxxxxxxx'
GFORM_URL = ''    # ex. 'https://forms.gle/xxxxxxxx'

SOURCES = {       # libellé du bouton -> (table SQL, export brut Web Scraper)
    'Books data': ('books', 'books_webscraper_brut.csv'),
    'Cars data': ('voitures_gaaraas', 'gaaraas_webscraper_brut.csv'),
}
OPT_SCRAPE = 'Scrape data using BeautifulSoup'
OPT_RAW = 'Download scraped data (Web Scraper, not cleaned)'
OPT_DASH = 'Dashboard of the cleaned data'
OPT_FORM = 'Evaluation forms'
OPTIONS = [OPT_SCRAPE, OPT_RAW, OPT_DASH, OPT_FORM]

st.set_page_config(page_title='My best data app', page_icon='📊', layout='wide')


@st.cache_resource
def preparer_base():
    sc.init_db()
    return True


preparer_base()


# --------------------------------------------------------------------------
# Style (fond, barre latérale, boutons)
# --------------------------------------------------------------------------
BRUIT = ('url("data:image/svg+xml;utf8,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' width=\'300\' height=\'300\'%3E'
         '%3Cfilter id=\'n\'%3E%3CfeTurbulence type=\'fractalNoise\' baseFrequency=\'0.8\' numOctaves=\'2\'/%3E'
         '%3CfeColorMatrix values=\'0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 .15 0\'/%3E%3C/filter%3E'
         '%3Crect width=\'100%25\' height=\'100%25\' filter=\'url(%23n)\'/%3E%3C/svg%3E")')


def fond():
    """Image data/background.(jpg|png) si elle existe (encodée en base64), sinon dégradé turquoise."""
    for nom, mime in [('background.jpg', 'jpeg'), ('background.jpeg', 'jpeg'), ('background.png', 'png')]:
        chemin = sc.DATA_DIR / nom
        if chemin.exists():
            b64 = base64.b64encode(chemin.read_bytes()).decode()
            return f'url("data:image/{mime};base64,{b64}")'
    return BRUIT + ', radial-gradient(circle at 25% 20%, #1a9bb5 0%, #0b6f87 50%, #08536a 100%)'


CSS = """
<style>
.stApp { background-color:#0b6f87; background-image:%s; background-size:cover; background-attachment:fixed; }
header[data-testid="stHeader"] { background:rgba(150,155,165,.9); }
[data-testid="stSidebar"] { background:#74b0e8; }
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] label p { color:#fff !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div { background:#9a9a9a; border:none; }
[data-testid="stSidebar"] [data-baseweb="select"] * { color:#fff; }
.hero { color:#fff; max-width:780px; margin:1rem auto 0; }
.hero-title { text-align:center; color:#111; font-weight:800; font-size:2.7rem; margin-bottom:1.2rem; }
.hero a { color:#33c5ff; }
.hero ul { margin-top:.6rem; }
.st-key-choices button { background:#9a9a9a; color:#fff; border:none; width:100%%; }
.st-key-choices button:hover { background:#b0b0b0; color:#fff; }
.st-key-choices [data-testid="stBaseButton-primary"] { background:#06394a; }
.st-key-panel { background:rgba(255,255,255,.95); padding:1.5rem; border-radius:12px; margin-top:1.5rem; }
</style>
"""
st.markdown(CSS % fond(), unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------
def fcfa(x):
    return f'{int(x):,}'.replace(',', ' ') + ' FCFA'


def curseur(label, serie, **kw):
    """Slider de plage ; renvoie (min, max) ou None si la série n'a qu'une valeur."""
    lo, hi = float(serie.min()), float(serie.max())
    if lo >= hi:
        return None
    return st.slider(label, lo, hi, (lo, hi), **kw)


def choisir(nom):
    st.session_state['source'] = nom      # callback : exécuté avant le rerun


if 'source' not in st.session_state:
    st.session_state['source'] = None
source = st.session_state['source']

# --------------------------------------------------------------------------
# Barre latérale
# --------------------------------------------------------------------------
st.sidebar.header('User Input Features')
max_pages = 100 if source == 'Cars data' else 50
pages = st.sidebar.selectbox('Pages indices', list(range(1, max_pages + 1)), index=1)
option = st.sidebar.selectbox('Options', OPTIONS)

# --------------------------------------------------------------------------
# En-tête et choix de la source
# --------------------------------------------------------------------------
st.markdown(
    '<div class="hero">'
    '<div class="hero-title">MY BEST DATA APP</div>'
    '<p>This app performs web scraping of data from two sources over multiple pages. '
    'We can also download the scraped data directly without scraping them again, '
    'explore a dashboard of the cleaned data, and fill in the evaluation forms.</p>'
    '<ul>'
    '<li><b>Python libraries:</b> base64, pandas, streamlit, requests, bs4</li>'
    '<li><b>Data source:</b> <a href="https://books.toscrape.com/" target="_blank">Books to Scrape</a> – '
    '<a href="https://www.gaaraas.com/fr/users/dakar-auto" target="_blank">Gaaraas</a></li>'
    '</ul></div>',
    unsafe_allow_html=True,
)

with st.container(key='choices'):
    _, centre, _ = st.columns([1, 1.2, 1])
    with centre:
        for nom in SOURCES:
            st.button(nom, key=f'btn_{nom}', on_click=choisir, args=(nom,),
                      type='primary' if source == nom else 'secondary')


# --------------------------------------------------------------------------
# Vues
# --------------------------------------------------------------------------
def vue_scraping(nom, nb_pages):
    table = SOURCES[nom][0]
    st.subheader(f'Scrape {nom.lower()} : {nb_pages} page(s)')
    if nom == 'Books data':
        st.caption('20 books per page, plus one request per book: about 5 seconds per page.')
    else:
        st.caption('Scraping stops by itself when a page has no more listings.')

    # bouton explicite : Streamlit relance le script à chaque changement de widget
    if st.button('Run scraping', type='primary'):
        barre = st.progress(0.0, text='Starting...')

        def avancer(i, n):
            barre.progress(i / n, text=f'Page {i}/{n}')

        if table == 'books':
            brut = sc.scrape_books(nb_pages, avancer)
            propre = sc.clean_books(brut)
        else:
            brut = sc.scrape_gaaraas(nb_pages, avancer)
            propre = sc.clean_gaaraas(brut)
        barre.empty()
        if brut.empty:
            st.error('No data retrieved: the website is unreachable or its structure has changed.')
        else:
            total = sc.save_table(table, propre, 'append')
            st.session_state['dernier'] = {'nom': nom, 'table': table, 'brut': brut,
                                           'propre': propre, 'total': total}

    # résultat gardé en session : il reste affiché après un clic sur un téléchargement
    dernier = st.session_state.get('dernier')
    if dernier:
        st.success(f"{dernier['nom']}: {len(dernier['brut'])} rows scraped, "
                   f"{dernier['total']} rows now in the SQL table.")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('**Raw data**')
            st.dataframe(dernier['brut'])
        with c2:
            st.markdown('**Cleaned data**')
            st.dataframe(dernier['propre'])
            st.download_button('Download cleaned data (CSV)',
                               dernier['propre'].to_csv(index=False).encode('utf-8'),
                               file_name=f"{dernier['table']}_clean.csv", mime='text/csv')


def vue_brut(nom):
    fichier = SOURCES[nom][1]
    chemin = sc.DATA_DIR / fichier
    st.subheader(f'Raw data of {nom.lower()} (Web Scraper, not cleaned)')
    if not chemin.exists():
        st.warning(f'File not found: data/{fichier}')
        return
    brut = pd.read_csv(chemin)
    st.write(f'{len(brut)} rows, {brut.shape[1]} columns')
    st.dataframe(brut.head(50))
    st.download_button(f'Download {fichier}', chemin.read_bytes(), file_name=fichier, mime='text/csv')


def dashboard_books(df):
    cats = st.multiselect('Categories', sorted(df['category'].unique()))
    if cats:
        df = df[df['category'].isin(cats)]
    plage = curseur('Price (£)', df['price'])
    if plage:
        df = df[df['price'].between(*plage)]
    if df.empty:
        st.warning('No book matches the filters.')
        return

    k1, k2, k3, k4 = st.columns(4)
    k1.metric('Books', len(df))
    k2.metric('Average price', f"£{df['price'].mean():.2f}")
    k3.metric('Average rating', f"{df['rating'].mean():.2f} / 5")
    k4.metric('In stock', f"{df['en_stock'].mean() * 100:.0f} %")

    g1, g2 = st.columns(2)
    with g1:
        st.markdown('**Books per category (top 15)**')
        st.bar_chart(df['category'].value_counts().head(15))
    with g2:
        st.markdown('**Rating distribution**')
        st.bar_chart(df['rating'].value_counts().sort_index())

    g3, g4 = st.columns(2)
    with g3:
        st.markdown('**Price distribution (£)**')
        classes = pd.cut(df['price'], bins=min(10, df['price'].nunique()), precision=0)
        histo = classes.value_counts().sort_index()
        histo.index = histo.index.astype(str)
        st.bar_chart(histo)
    with g4:
        st.markdown('**Average price per category (10 most frequent)**')
        top = df['category'].value_counts().head(10).index
        st.bar_chart(df[df['category'].isin(top)].groupby('category')['price'].mean().round(2))

    st.markdown('**Data**')
    st.dataframe(df)


def dashboard_gaaraas(df):
    f1, f2 = st.columns(2)
    marques = f1.multiselect('Brands', sorted(df['marque'].unique()))
    boites = f2.multiselect('Gearbox', sorted(df['boite'].unique()))
    if marques:
        df = df[df['marque'].isin(marques)]
    if boites:
        df = df[df['boite'].isin(boites)]
    plage = curseur('Price (FCFA)', df['prix'], step=50000.0)
    if plage:
        df = df[df['prix'].between(*plage)]
    if df.empty:
        st.warning('No listing matches the filters.')
        return

    k1, k2, k3, k4 = st.columns(4)
    k1.metric('Listings', len(df))
    k2.metric('Median price', fcfa(df['prix'].median()))
    k3.metric('Median mileage', f"{int(df['km'].median()):,} km".replace(',', ' '))
    k4.metric('Automatic gearbox', f"{(df['boite'] == 'Automatique').mean() * 100:.0f} %")

    g1, g2 = st.columns(2)
    with g1:
        st.markdown('**Listings per brand (top 10)**')
        st.bar_chart(df['marque'].value_counts().head(10))
    with g2:
        st.markdown('**Median price per brand (10 most frequent, FCFA)**')
        top = df['marque'].value_counts().head(10).index
        st.bar_chart(df[df['marque'].isin(top)].groupby('marque')['prix'].median())

    g3, g4 = st.columns(2)
    with g3:
        st.markdown('**Price vs vehicle age**')
        st.scatter_chart(df, x='age', y='prix')
    with g4:
        st.markdown('**Listings per vehicle year**')
        st.bar_chart(df['annee'].value_counts().sort_index())

    st.markdown('**Data**')
    st.dataframe(df)


def vue_dashboard(nom):
    table = SOURCES[nom][0]
    st.subheader(f'Dashboard: {nom.lower()} (cleaned data from the SQL database)')
    donnees = sc.read_table(table)
    if donnees.empty:
        st.info('The table is empty. Run a scraping first.')
    elif table == 'books':
        dashboard_books(donnees)
    else:
        dashboard_gaaraas(donnees)

    with st.expander('Explore the SQL database (read only)'):
        st.caption('Tables: books, voitures_gaaraas')
        requete = st.text_area(
            'SQL query',
            'SELECT marque, COUNT(*) AS listings, ROUND(AVG(prix)) AS average_price\n'
            'FROM voitures_gaaraas GROUP BY marque ORDER BY listings DESC LIMIT 10',
            height=110,
        )
        if st.button('Run query'):
            try:
                st.dataframe(sc.run_query(requete))
            except Exception as e:
                st.error(f'Error: {e}')


def vue_formulaires():
    st.subheader('Evaluate the application')
    st.write('Please fill in one of the two forms (or both).')
    c1, c2 = st.columns(2)
    for col, nom, url in [(c1, 'Kobo form', KOBO_URL), (c2, 'Google Forms form', GFORM_URL)]:
        with col:
            if url:
                st.link_button(nom, url, type='primary')
            else:
                st.info(f'{nom}: link to fill in at the top of app.py.')


# --------------------------------------------------------------------------
# Contenu selon la source (boutons) et l'option (barre latérale)
# --------------------------------------------------------------------------
if option == OPT_FORM or source:
    with st.container(key='panel'):
        if option == OPT_FORM:
            vue_formulaires()
        elif option == OPT_SCRAPE:
            vue_scraping(source, pages)
        elif option == OPT_RAW:
            vue_brut(source)
        else:
            vue_dashboard(source)
else:
    st.markdown('<p style="text-align:center;color:#fff;margin-top:1.5rem">'
                'Choose a data source above to start.</p>', unsafe_allow_html=True)
