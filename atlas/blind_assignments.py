"""Reserve one independent review slot under the caller's transaction."""
from .op_common import clock, event, ins, need, role, shift, utc


def eligible(connection, user, project_id, attempt_id):
    role(user, "reviewer", "qa", "expert")
    attempt = connection.execute("""
        SELECT a.contributor_id, a.status, w.domain_id, coalesce(m.required_reviews, 1) AS required
        FROM attempts a
        JOIN work_items w ON w.id = a.task_id
        JOIN op_members member ON member.project_id = w.project_id AND member.user_id = ?
        LEFT JOIN op_task_meta m ON m.task_id = w.id
        WHERE a.id = ? AND w.project_id = ?
          AND a.id = (SELECT z.id FROM attempts z WHERE z.task_id = w.id ORDER BY z.attempt_no DESC LIMIT 1)
        """, (user["id"], attempt_id, project_id)).fetchone()
    need(attempt, "Attempt unavailable for independent review.", 404)
    need(attempt["status"] == "submitted", "Attempt is closed for independent review.", 409)
    need(attempt["contributor_id"] != user["id"], "Self-review is prohibited.", 403)
    previous_vote = connection.execute(
        "SELECT 1 FROM reviews WHERE attempt_id = ? AND reviewer_id = ?", (attempt_id, user["id"])
    ).fetchone()
    need(not previous_vote, "Your independent decision is already recorded.", 409)
    restriction = connection.execute("""
        SELECT 1 FROM op_qualifications
        WHERE project_id = ? AND worker_id = ? AND domain_id = ? AND status != 'qualified'
        """, (project_id, user["id"], attempt["domain_id"])).fetchone()
    now = clock(connection)
    unavailable = connection.execute("""
        SELECT 1 FROM op_shifts
        WHERE project_id = ? AND worker_id = ? AND hours = 0 AND start_at <= ? AND end_at > ?
        """, (project_id, user["id"], now, now)).fetchone()
    need(not restriction and not unavailable, "Current project qualification or shift is unavailable.", 403)
    return attempt["required"]


def current(connection, user, attempt_id):
    return connection.execute("""
        SELECT id, assigned_at, expires_at, system_expires FROM op_blind_assignments
        WHERE attempt_id = ? AND reviewer_id = ? AND status = 'reserved' AND expires_at > ? AND system_expires > ?
        """, (attempt_id, user["id"], clock(connection), utc())).fetchone()


def reserve(connection, user, project_id, attempt_id):
    seats = eligible(connection, user, project_id, attempt_id)
    now, system_now = clock(connection), utc()
    connection.execute("""
        UPDATE op_blind_assignments SET status = 'expired', finished_at = ?
        WHERE attempt_id = ? AND status = 'reserved' AND (expires_at <= ? OR system_expires <= ?)
        """, (now, attempt_id, now, system_now))
    active = connection.execute("""
        SELECT id, reviewer_id FROM op_blind_assignments WHERE attempt_id = ? AND status = 'reserved'
        """, (attempt_id,)).fetchall()
    for assignment in active:
        if assignment["reviewer_id"] == user["id"]:
            return assignment["id"]

    votes = connection.execute("""
        SELECT count(*) FROM reviews WHERE attempt_id = ? AND decision IN ('accept', 'return')
        """, (attempt_id,)).fetchone()[0]
    need(len(active) + votes < seats, "The independent review slots are reserved. Select another attempt or retry after expiry.", 409)
    deadline = shift(now, hours=2)
    assignment_id = ins(
        connection, "op_blind_assignments", project_id=project_id, attempt_id=attempt_id,
        reviewer_id=user["id"], status="reserved", assigned_at=now, expires_at=deadline,
        system_expires=shift(system_now, hours=2),
    )
    event(connection, project_id, user, "reserve", "review", attempt_id, "Assigned one independent review slot.",
          after={"assignment_id": assignment_id, "expires_at": deadline})
    return assignment_id


def relinquish(connection, user, project_id, attempt_id):
    assignment = current(connection, user, attempt_id)
    need(assignment, "No active reservation for your identity.", 409)
    connection.execute("UPDATE op_blind_assignments SET status = 'released', finished_at = ? WHERE id = ?",
                       (clock(connection), assignment["id"]))
    event(connection, project_id, user, "unreserve", "review", attempt_id, "Independent reviewer released their slot.",
          after={"assignment_id": assignment["id"]})
    return assignment["id"]


def complete(connection, user, attempt_id, vote_id, closed):
    now = clock(connection)
    connection.execute("""
        UPDATE op_blind_assignments SET status = 'completed', review_id = ?, finished_at = ?
        WHERE attempt_id = ? AND reviewer_id = ? AND status = 'reserved'
        """, (vote_id, now, attempt_id, user["id"]))
    if closed:
        connection.execute("""
            UPDATE op_blind_assignments SET status = 'closed', finished_at = ?
            WHERE attempt_id = ? AND status = 'reserved'
            """, (now, attempt_id))
