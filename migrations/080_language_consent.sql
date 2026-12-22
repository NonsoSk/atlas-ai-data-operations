-- Clients and transferable project archives require the recorded speaker purpose and consent version.
CREATE TABLE IF NOT EXISTS op_language_export_consents (
    speaker_id INTEGER NOT NULL REFERENCES op_speakers(id),
    consent_version INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    recorder_id INTEGER NOT NULL REFERENCES users(id),
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (speaker_id, consent_version)
);
CREATE TABLE IF NOT EXISTS op_linguistic_qualifications (
    project_id INTEGER NOT NULL REFERENCES projects(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    language TEXT NOT NULL,
    dialect TEXT NOT NULL,
    evidence TEXT NOT NULL,
    recorded_by INTEGER NOT NULL REFERENCES users(id),
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (project_id, user_id, language, dialect)
);
CREATE TABLE IF NOT EXISTS op_participant_collections (
    speaker_id INTEGER PRIMARY KEY REFERENCES op_speakers(id),
    registered_at TEXT NOT NULL
);
