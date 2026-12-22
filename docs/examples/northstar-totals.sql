-- Northstar, project 1, all task creation dates and cohorts.
-- Count each work item once. Price each active ledger entry once, including
-- project-wide postings. Outcomes reflect the current simulated clock.
WITH cutoff AS (
    SELECT value AS at_utc FROM world_meta WHERE key = 'demo_clock'
),
tasks AS (
    SELECT COUNT(*) AS accepted_tasks
    FROM work_items
    WHERE project_id = 1 AND status = 'accepted'
),
money AS (
    SELECT
        COALESCE(SUM(CASE WHEN kind = 'revenue' THEN amount_cents END), 0) AS earned_cents,
        COALESCE(SUM(CASE WHEN kind = 'cost'    THEN amount_cents END), 0) AS cost_cents
    FROM ledger AS l
    WHERE l.project_id = 1 AND l.event_at <= (SELECT at_utc FROM cutoff)
        AND NOT EXISTS (
            SELECT 1 FROM finance_reversals AS r
            WHERE r.ledger_id = l.id AND r.event_at <= (SELECT at_utc FROM cutoff)
        )
)
SELECT accepted_tasks, earned_cents, cost_cents, earned_cents - cost_cents AS contribution_cents
FROM tasks CROSS JOIN money;
