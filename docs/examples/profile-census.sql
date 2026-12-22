-- Run on one freshly generated baseline. All counts cover that file's entire history.
SELECT
  (SELECT count(*) FROM work_items) AS work_items,
  (SELECT count(DISTINCT task_id) FROM attempts) AS tasks_with_submissions,
  (SELECT count(*) FROM attempts) AS submission_attempts,
  (SELECT count(*) FROM attempts WHERE attempt_no > 1) AS later_attempts,
  (SELECT count(*) FROM reviews) AS review_decisions,
  (SELECT count(DISTINCT attempt_id) FROM reviews) AS attempts_reviewed,
  (SELECT count(*) FROM payments) AS simulated_payments,
  (SELECT count(*) FROM world_deliveries) AS historical_deliveries,
  (SELECT count(*) FROM world_deliveries WHERE client_decision = 'accepted') AS client_accepted;
