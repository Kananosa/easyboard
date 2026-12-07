// 对照组：调用编辑器自带的自动布局（作业模式），等待完成。需在 pcb_prepare 之后执行（已导入并画好板框）。
const sleep = (ms) => new Promise((r) => eda.sys_Timer.setTimeoutTimer('easyboard-' + Math.random(), ms, r));
const job = await eda.pcb_Document.startAutoLayout();
let status;
const t0 = Date.now();
while (job && job.jobId && Date.now() - t0 < 300000) {
  await sleep(1000);
  status = await eda.pcb_Document.getAutoJobStatus(job.jobId);
  if (!status || ['completed', 'failed', 'cancelled', 'canceled', 'error'].includes(String(status.state).toLowerCase())) break;
}
return { job, status, ms: Date.now() - t0 };
