-- Schema initial SENTINEL Tresorerie (S0).
-- Convention : montants en FCFA, taux en pourcentage (ex. 8.29), maturites en jours.

CREATE TYPE statut_donnee AS ENUM ('officielle', 'non_officielle', 'reconstruite');
CREATE TYPE niveau_alerte AS ENUM ('info', 'attention', 'critique');
CREATE TYPE source_document AS ENUM ('beac', 'tresor_national', 'presse', 'manuel');
CREATE TYPE methode_extraction AS ENUM ('regex', 'llm', 'manuel');

CREATE TABLE emetteur (
    id SERIAL PRIMARY KEY,
    code_pays CHAR(2) NOT NULL UNIQUE,          -- ISO 3166-1 alpha-2 : CM, GA, CG, TD, CF, GQ
    nom VARCHAR(100) NOT NULL,
    nom_normalise VARCHAR(100) NOT NULL         -- forme canonique utilisee partout (ex. "Republique Centrafricaine")
);

CREATE TABLE document_source (
    id SERIAL PRIMARY KEY,
    url TEXT,
    chemin_fichier TEXT NOT NULL,
    md5 CHAR(32) NOT NULL UNIQUE,
    date_collecte TIMESTAMPTZ NOT NULL DEFAULT now(),
    type_document VARCHAR(50) NOT NULL,         -- communique_annonce, communique_resultat, calendrier_trimestriel, ...
    source source_document NOT NULL,
    metadonnees JSONB
);

CREATE TABLE calendrier_emission (
    id SERIAL PRIMARY KEY,
    emetteur_id INTEGER NOT NULL REFERENCES emetteur(id),
    annee INTEGER NOT NULL,
    trimestre SMALLINT NOT NULL CHECK (trimestre BETWEEN 1 AND 4),
    instrument VARCHAR(10) NOT NULL,            -- BTA, OTA
    maturite_jours INTEGER NOT NULL,
    date_prevue DATE,
    montant_prevu NUMERIC(18, 2),
    document_source_id INTEGER REFERENCES document_source(id)
);

CREATE TABLE adjudication (
    id SERIAL PRIMARY KEY,
    emetteur_id INTEGER NOT NULL REFERENCES emetteur(id),
    instrument VARCHAR(10) NOT NULL,
    maturite_jours INTEGER NOT NULL,
    date_adjudication DATE NOT NULL,
    date_reglement DATE,
    date_echeance DATE,
    montant_annonce NUMERIC(18, 2),
    total_offres NUMERIC(18, 2),
    montant_servi NUMERIC(18, 2),
    taux_moyen_pondere NUMERIC(6, 3),
    taux_marginal NUMERIC(6, 3),
    taux_souscription NUMERIC(6, 3),            -- total_offres / montant_annonce, en %
    statut statut_donnee NOT NULL DEFAULT 'officielle',
    confidence_score NUMERIC(4, 3),             -- 0..1
    extraction_method methode_extraction,
    document_source_annonce_id INTEGER REFERENCES document_source(id),
    document_source_resultat_id INTEGER REFERENCES document_source(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (date_reglement IS NULL OR date_reglement >= date_adjudication),
    CHECK (date_echeance IS NULL OR date_echeance > date_adjudication),
    CHECK (montant_servi IS NULL OR total_offres IS NULL OR montant_servi <= total_offres),
    CHECK (taux_marginal IS NULL OR taux_moyen_pondere IS NULL OR taux_marginal >= taux_moyen_pondere)
);

CREATE UNIQUE INDEX adjudication_unique_evenement
    ON adjudication (emetteur_id, instrument, maturite_jours, date_adjudication);

CREATE TABLE courbe_rendement (
    id SERIAL PRIMARY KEY,
    emetteur_id INTEGER NOT NULL REFERENCES emetteur(id),
    mois DATE NOT NULL,                         -- premier jour du mois
    maturite_jours INTEGER NOT NULL,
    rendement NUMERIC(6, 3) NOT NULL,
    statut statut_donnee NOT NULL DEFAULT 'officielle',
    document_source_id INTEGER REFERENCES document_source(id),
    UNIQUE (emetteur_id, mois, maturite_jours)
);

CREATE TABLE politique_monetaire (
    id SERIAL PRIMARY KEY,
    date_decision DATE NOT NULL UNIQUE,
    tiao NUMERIC(5, 3) NOT NULL,
    document_source_id INTEGER REFERENCES document_source(id)
);

CREATE TABLE programme_annuel (
    id SERIAL PRIMARY KEY,
    emetteur_id INTEGER NOT NULL REFERENCES emetteur(id),
    annee INTEGER NOT NULL,
    montant_prevu_total NUMERIC(18, 2),
    document_source_id INTEGER REFERENCES document_source(id),
    UNIQUE (emetteur_id, annee)
);

CREATE TABLE evenement (
    id SERIAL PRIMARY KEY,
    emetteur_id INTEGER REFERENCES emetteur(id),
    date_evenement DATE NOT NULL,
    type_evenement VARCHAR(50) NOT NULL,        -- emission_ratee, sous_souscription, retard_paiement, revision_programme, changement_tiao
    niveau niveau_alerte NOT NULL,
    description TEXT NOT NULL,
    document_source_id INTEGER REFERENCES document_source(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE prevision (
    id SERIAL PRIMARY KEY,
    adjudication_id INTEGER NOT NULL REFERENCES adjudication(id),
    taux_prevu NUMERIC(6, 3) NOT NULL,
    borne_basse NUMERIC(6, 3),
    borne_haute NUMERIC(6, 3),
    version_modele VARCHAR(20) NOT NULL,
    facteurs JSONB,                             -- {"feature": contribution, ...}, 5 plus contributeurs
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_adjudication_emetteur_date ON adjudication (emetteur_id, date_adjudication);
CREATE INDEX idx_courbe_emetteur_mois ON courbe_rendement (emetteur_id, mois);
CREATE INDEX idx_evenement_date ON evenement (date_evenement);
