CREATE TABLE IF NOT EXISTS organizations(id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE,kind TEXT NOT NULL CHECK(kind IN ('operator','client')),client_id INTEGER UNIQUE REFERENCES clients,parent_id INTEGER REFERENCES organizations);
CREATE TABLE IF NOT EXISTS organization_memberships(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users,organization_id INTEGER NOT NULL REFERENCES organizations,role TEXT NOT NULL,valid_from TEXT NOT NULL,valid_until TEXT,UNIQUE(user_id,organization_id,valid_from),CHECK(valid_until IS NULL OR valid_until>=valid_from));
CREATE TABLE IF NOT EXISTS teams(id INTEGER PRIMARY KEY,organization_id INTEGER NOT NULL REFERENCES organizations,name TEXT NOT NULL,UNIQUE(organization_id,name));
CREATE TABLE IF NOT EXISTS team_memberships(id INTEGER PRIMARY KEY,team_id INTEGER NOT NULL REFERENCES teams,membership_id INTEGER NOT NULL REFERENCES organization_memberships,valid_from TEXT NOT NULL,valid_until TEXT,UNIQUE(team_id,membership_id,valid_from));
CREATE TABLE IF NOT EXISTS contracts(id INTEGER PRIMARY KEY,project_id INTEGER NOT NULL UNIQUE REFERENCES projects,client_org_id INTEGER NOT NULL REFERENCES organizations,operator_org_id INTEGER NOT NULL REFERENCES organizations,budget_cents INTEGER NOT NULL,currency TEXT NOT NULL DEFAULT 'USD',start_at TEXT NOT NULL,due_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS contract_statements(brief_id INTEGER PRIMARY KEY REFERENCES op_briefs,contract_id INTEGER NOT NULL REFERENCES contracts);
CREATE TABLE IF NOT EXISTS rubric_dimensions(id INTEGER PRIMARY KEY,project_id INTEGER NOT NULL,revision INTEGER NOT NULL,dimension TEXT NOT NULL,weight INTEGER NOT NULL CHECK(weight>0),UNIQUE(project_id,revision,dimension),FOREIGN KEY(project_id,revision) REFERENCES op_versions(project_id,revision));
CREATE TABLE IF NOT EXISTS rubric_anchors(id INTEGER PRIMARY KEY,dimension_id INTEGER NOT NULL REFERENCES rubric_dimensions,score INTEGER NOT NULL CHECK(score BETWEEN 0 AND 2),anchor TEXT NOT NULL,UNIQUE(dimension_id,score));
CREATE TABLE IF NOT EXISTS event_organizations(event_id INTEGER PRIMARY KEY REFERENCES op_events,organization_id INTEGER NOT NULL REFERENCES organizations);
CREATE INDEX IF NOT EXISTS membership_dates ON organization_memberships(user_id,valid_from,valid_until);
CREATE TRIGGER IF NOT EXISTS provenance_for_event AFTER INSERT ON op_events BEGIN
 INSERT OR IGNORE INTO event_organizations(event_id,organization_id)
 SELECT NEW.id,m.organization_id FROM organization_memberships m WHERE m.user_id=NEW.actor_id AND m.valid_from<=NEW.event_at AND (m.valid_until IS NULL OR m.valid_until>=NEW.event_at) ORDER BY m.valid_from DESC LIMIT 1;
END;
CREATE TRIGGER IF NOT EXISTS statement_for_brief AFTER INSERT ON op_briefs BEGIN
 INSERT OR IGNORE INTO contract_statements SELECT NEW.id,id FROM contracts WHERE project_id=NEW.project_id;
END;
CREATE TRIGGER IF NOT EXISTS dimensions_for_version AFTER INSERT ON op_versions BEGIN
 INSERT OR IGNORE INTO rubric_dimensions(project_id,revision,dimension,weight) VALUES(NEW.project_id,NEW.revision,'Source evidence',40),(NEW.project_id,NEW.revision,'Task correctness',40),(NEW.project_id,NEW.revision,'Instruction adherence',20);
END;
CREATE TRIGGER IF NOT EXISTS anchors_for_dimension AFTER INSERT ON rubric_dimensions BEGIN
 INSERT OR IGNORE INTO rubric_anchors(dimension_id,score,anchor) VALUES
 (NEW.id,0,CASE NEW.dimension WHEN 'Source evidence' THEN 'Required reference is missing or points to a different source.' WHEN 'Task correctness' THEN 'The verified output contradicts the claimed result.' ELSE 'A prohibited shortcut or tool was used.' END),
 (NEW.id,1,CASE NEW.dimension WHEN 'Source evidence' THEN 'Source is identifiable but the cited boundary is ambiguous.' WHEN 'Task correctness' THEN 'The work is partially correct and needs correction.' ELSE 'An instruction is incomplete and recoverable.' END),
 (NEW.id,2,CASE NEW.dimension WHEN 'Source evidence' THEN 'The cited source and precise boundary support the claim.' WHEN 'Task correctness' THEN 'Independent recomputation agrees with the saved result.' ELSE 'Required fields and allowed-tool policy are satisfied.' END);
END;
