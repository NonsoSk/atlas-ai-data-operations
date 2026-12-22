"""Project export eligibility. Free-text purpose alone cannot authorize a transfer."""
GRANT = """EXISTS (SELECT 1 FROM op_language_export_consents g
           WHERE g.speaker_id=v.id AND g.consent_version=v.consent_version AND g.purpose=v.purpose)"""


def ineligible_release_samples(c,project,release):
    # Compare every pinned item on every client read, including archives frozen before consent scopes existed.
    return [r[0] for r in c.execute("""SELECT json_extract(x.value,'$.id') FROM op_releases r,json_each(r.manifest,'$.samples') x
        LEFT JOIN op_samples s ON s.id=json_extract(x.value,'$.id') AND s.project_id=r.project_id
        LEFT JOIN op_speakers v ON v.id=s.speaker_id AND v.project_id=r.project_id
        WHERE r.project_id=? AND r.id=? AND (s.id IS NULL OR v.id IS NULL OR v.consent_status!='active'
        OR s.status!='verified' OR v.consent_version IS NOT json_extract(x.value,'$.consent_version')
        OR json_extract(x.value,'$.client_release_consent') IS NOT 1 OR v.purpose IS NOT json_extract(x.value,'$.purpose')
        OR NOT """+GRANT+")",(project,release))]
