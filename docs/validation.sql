-- Synthetic data • Portfolio simulation
-- Read-only SQLite checks. Each invariant query returns the number of violations.
PRAGMA foreign_key_check;

-- submission before work creation
SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.submitted_at<w.created_at;

-- review before submission
SELECT count(*) FROM reviews r JOIN attempts a ON a.id=r.attempt_id WHERE r.created_at<a.submitted_at;

-- own or unqualified review
SELECT count(*) FROM reviews r JOIN attempts a ON a.id=r.attempt_id JOIN users u ON u.id=r.reviewer_id
                                     WHERE r.reviewer_id=a.contributor_id OR u.role NOT IN ('reviewer','expert','qa','lead');

-- correction without prior return
SELECT count(*) FROM attempts a WHERE a.attempt_no>1 AND NOT EXISTS(
                                         SELECT 1 FROM attempts earlier JOIN reviews r ON r.attempt_id=earlier.id WHERE
                                         earlier.task_id=a.task_id AND earlier.attempt_no=a.attempt_no-1 AND
                                         r.created_at<=a.submitted_at AND r.decision='return');

-- accepted without human support
SELECT count(*) FROM attempts a WHERE a.status='accepted' AND NOT EXISTS(
                                       SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='accept');

-- historical delivery without evidence
SELECT count(*) FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id WHERE trim(a.evidence)='';

-- wrong delivery grain
SELECT count(*) FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id WHERE d.task_id!=a.task_id
                               OR a.status!='accepted' OR d.delivered_at<a.submitted_at;

-- payment differs from earning allocations
SELECT count(*) FROM (SELECT p.id,p.amount_cents,coalesce(sum(l.amount_cents),0) line_total
                               FROM payments p LEFT JOIN world_settlements s ON s.payment_id=p.id LEFT JOIN ledger l ON l.id=s.ledger_id
                               GROUP BY p.id HAVING p.amount_cents!=line_total);

-- wrong beneficiary or premature payment
SELECT count(*) FROM world_settlements s JOIN ledger l ON l.id=s.ledger_id
                               JOIN payments p ON p.id=s.payment_id WHERE p.user_id!=l.user_id OR p.event_at<l.event_at OR l.kind!='cost';

-- wrong recognized historical revenue
SELECT count(*) FROM (SELECT d.task_id,d.client_decision, COUNT(l.id) matched
                               FROM world_deliveries d LEFT JOIN ledger l ON l.source_key=('delivery:'||d.task_id)
                               GROUP BY d.task_id HAVING matched != CASE WHEN client_decision='accepted' THEN 1 ELSE 0 END);

-- quota mismatch
SELECT count(*) FROM (SELECT p.id,p.target,sum(q.target) total FROM projects p LEFT JOIN world_quotas q
                               ON q.project_id=p.id GROUP BY p.id HAVING total IS NULL OR total!=p.target);

-- attempt outside workforce schedule
SELECT count(*) FROM attempts a JOIN world_workers w ON w.user_id=a.contributor_id
                               WHERE a.submitted_at<w.start_at OR (w.end_at IS NOT NULL AND a.submitted_at>=w.end_at);

-- attempt outside project window
SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id JOIN projects p ON p.id=w.project_id
                               WHERE a.submitted_at<p.start_at OR a.submitted_at>p.due_at;
