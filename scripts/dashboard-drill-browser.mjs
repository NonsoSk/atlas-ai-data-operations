import assert from 'node:assert/strict';

export async function verifyDashboardEvidence(page,origin){
  await page.goto(origin+'/#view=dashboard&project=1');await page.reload();
  const filter={cohort:'Juniper',domain:'6',version:'1',language:'en'};
  await page.getByRole('button',{name:/^Filters/}).click();
  for(const [name,v] of Object.entries(filter))await page.locator('dialog [name="'+name+'"]').fill(v);
  await page.getByRole('button',{name:'Apply filters'}).click();
  const tile=page.locator('.kpi').filter({hasText:'Accepted tasks'});
  const pending=page.waitForResponse(r=>r.url().includes('/api/dashboard-evidence?'));
  await tile.click();const response=await pending;assert.ok(response.ok());
  const data=await response.json();assert.deepEqual(data.filters,filter);
  let drawer=page.getByRole('dialog',{name:'Metric source records'});
  await drawer.getByText(/Cohort Juniper/).waitFor();
  assert.ok(data.rows.length&&data.total===Number((await tile.locator('strong').innerText()).replaceAll(',','')));
  for(const row of data.rows)assert.ok(row.cohort==='Juniper'&&row.domain_id===6&&row.guideline_version===1);
  const picked=data.rows[0].source_id;
  await drawer.getByRole('link',{name:new RegExp('^#'+picked+' ·')}).click();
  await page.getByText('RECORD '+picked,{exact:true}).waitFor();
  assert.equal(new URLSearchParams(new URL(page.url()).hash.slice(1)).get('view'),'tasks');
  await page.goBack();drawer=page.getByRole('dialog',{name:'Metric source records'});
  await drawer.getByText(/Cohort Juniper/).waitFor();await drawer.getByRole('button',{name:'Close panel'}).click();
  const alert=page.getByRole('button',{name:/^Corrective action · incident #/}).first();
  const incident=Number((await alert.innerText()).match(/#(\d+)/)[1]);
  await alert.click();drawer=page.getByRole('dialog',{name:'Corrective action'});
  await drawer.locator('[name=title]').fill('Dashboard independent range check');
  await drawer.locator('[name=reason]').fill('Reconcile the signed amount against the reviewed cells.');
  const action=page.waitForResponse(r=>r.url().includes('/api/modules/incidents/actions/remediate')&&r.request().method()==='POST');
  await drawer.getByRole('button',{name:'Assign corrective action'}).click();
  assert.ok((await action).ok());await drawer.getByText(/Saved corrective action/).waitFor();
  await page.reload();await page.getByRole('button',{name:'Corrective action · incident #'+incident}).click();
  drawer=page.getByRole('dialog',{name:'Corrective action'});await drawer.getByText('Dashboard independent range check',{exact:true}).waitFor();
  await drawer.getByRole('link',{name:new RegExp('^Incident #'+incident+' ·')}).click();
  await page.getByText('RECORD '+incident,{exact:true}).waitFor();
  return {label:'Synthetic data • Portfolio simulation',project_id:1,metric:'throughput',scope:filter,
    matched_task_ids:data.rows.map(r=>r.source_id),matching_total:data.total,opened_task_id:picked,
    retained_scope_on_browser_back:true,incident_id:incident,action_title:'Dashboard independent range check',
    action_persisted_after_reload:true,source_incident_link_opened:true};
}
