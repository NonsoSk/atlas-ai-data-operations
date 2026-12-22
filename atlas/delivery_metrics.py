"""One published delivery opportunity per compact historic record or frozen release item."""
# The caller supplies scoped work_items. A decision survives withdrawal; a withdrawn
# item without a decision is no longer an actionable client request.
DELIVERED_ITEMS="""
    SELECT w.id task_id,d.delivered_at published_at,0 source_order,d.task_id item_id,
           CASE WHEN d.decided_at<=clock.at_time THEN d.client_decision END decision,0 withdrawn
    FROM scoped w JOIN world_deliveries d ON d.task_id=w.id
    CROSS JOIN (SELECT value at_time FROM world_meta WHERE key='demo_clock') clock
    WHERE d.delivered_at<=clock.at_time
    UNION ALL
    SELECT w.id,r.published_at,1,i.id,
           CASE WHEN i.client_decision IS NOT NULL AND coalesce((
               SELECT min(e.event_at) FROM op_events e WHERE e.project_id=r.project_id AND e.resource='client'
               AND e.resource_id=r.id AND e.action=i.client_decision AND json_extract(e.after_json,'$.task_id')=i.task_id
           ),r.published_at)<=clock.at_time THEN i.client_decision END,
           r.status='withdrawn' AND coalesce((SELECT min(x.created_at) FROM op_withdrawals x WHERE x.release_id=r.id),r.published_at)<=clock.at_time
    FROM scoped w JOIN op_items i ON i.task_id=w.id JOIN op_releases r ON r.id=i.release_id
    CROSS JOIN (SELECT value at_time FROM world_meta WHERE key='demo_clock') clock
    WHERE r.published_at<=clock.at_time
"""
