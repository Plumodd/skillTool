import{readBrowserEvaluateData}from"./browser.mjs";import{normalizePersonalChoiceLabel,PERSONAL_CHOICE_LABEL_RUNTIME}from"./personal-info-labels.mjs";import{workflowError}from"./schema.mjs";import{askUser}from"../harness.mjs";const PERSONAL_INFO_HANDLINGS=new Set(["clarify_before_answers","remind_after_answers","none"]);const PERSONAL_INFO_PROGRESS_SETTLE_TIMEOUT_MS=6000;const PERSONAL_INFO_PROGRESS_POLL_INTERVAL_MS=120;const PERSONAL_INFO_COMPLETION_POLICIES=new Set(["visible_answer_surface","required_fields_only"]);const PERSONAL_INFO_GATE_POLICIES=new Set(["markup_required","profile_inputs_with_progress"]);const SAFE_PERSONAL_FIELD_LABELS=[[/(身份证|证件)/i,"身份证信息"],[/(手机|电话)/i,"联系电话"],[/(email|邮箱)/i,"邮箱"],[/(员工编号)/i,"员工编号"],[/(职工号)/i,"职工号"],[/(工号)/i,"工号"],[/(学号)/i,"学号"],[/(姓名|名字|name)/i,"姓名"],[/(部门|所属组织)/i,"部门"],[/(班级)/i,"班级"],[/(单位|公司|机构|企业)/i,"单位"],[/(岗位|职务)/i,"岗位"],[/(地址)/i,"地址"]];export const PERSONAL_INFO_FACT_EXPRESSION=`((arg) => {
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const personalChoiceRuntime = ${JSON.stringify(PERSONAL_CHOICE_LABEL_RUNTIME)}
  const isVisible = el => {
    if (!el) return false
    for (let current = el; current; current = current.parentElement) {
      if (current.hidden) return false
      const inline = current.style || {}
      if (inline.display === 'none' || inline.visibility === 'hidden') return false
      try {
        const style = window.getComputedStyle?.(current)
        if (style?.display === 'none' || style?.visibility === 'hidden') return false
      } catch {}
    }
    return true
  }
  const textOf = el => norm(el?.textContent)
  const editable = el => {
    if (!isVisible(el) || el.disabled === true || el.readOnly === true) return false
    const tag = String(el?.tagName || '').toLowerCase()
    const type = String(el?.getAttribute?.('type') || '').toLowerCase()
    if (tag === 'textarea') return true
    if (tag === 'select') return true
    if (tag === 'input') return !['hidden','button','submit','reset','image','password','radio','checkbox','file'].includes(type)
    return el?.isContentEditable === true || String(el?.getAttribute?.('contenteditable') || '').toLowerCase() === 'true'
  }
  const staticChoiceLabel = el => {
    if (!el) return ''
    const clone = el.cloneNode?.(true)
    if (!clone?.querySelectorAll) return textOf(el)
    for (const control of clone.querySelectorAll('input[type="radio"],input[type="checkbox"]')) {
      const wrapper = control.closest?.('label,.ui-radio,.ui-checkbox,.option,.item')
      if (wrapper && wrapper !== clone) wrapper.remove()
      else control.remove?.()
    }
    return norm(clone.textContent)
  }
  const associatedLabels = el => {
    const labels = []
    const id = norm(el?.getAttribute?.('id'))
    if (id) {
      try {
        for (const label of document.querySelectorAll('label[for="' + CSS.escape(id) + '"]')) labels.push(textOf(label))
      } catch {}
    }
    const wrapping = el?.closest?.('label')
    if (wrapping) labels.push(textOf(wrapping))
    // WJX 的考生信息可能把多个输入框放在同一个 field 中，但每个输入框仍有独立表格行。
    // 优先读取当前行中不包含该控件的表头/单元格，避免三个控件共享整段容器文本。
    const row = el?.closest?.('tr')
    if (row) {
      for (const cell of row.children || []) {
        const tag = String(cell?.tagName || '').toLowerCase()
        if ((tag === 'th' || tag === 'td') && !cell.contains?.(el)) labels.push(textOf(cell))
      }
      labels.push(norm(row.getAttribute?.('aria-label') || row.getAttribute?.('title')))
    }
    const container = el?.closest?.('.field,.ui-field-contain,.fieldcontain,[data-field],[data-question]')
    if (container) {
      const editableControls = [...(container.querySelectorAll?.('input,textarea,select,[contenteditable="true"]') || [])]
        .filter(editable)
      const hasSingleEditableControl = editableControls.length <= 1
      const label = hasSingleEditableControl
        ? container.querySelector?.('label,.field-label,.ui-field-contain-label,.label')
        : undefined
      if (label) labels.push(textOf(label))
      // WJX 等站点常将“姓名/部门/工号”直接置于 field 容器文本中而不使用 label。
      // 仅在容器只归属一个可编辑控件且不含选择题控件时读取其静态文本，避免共享容器
      // 把多个字段绑定成同一标签，也避免题干中的“姓名”等词把选择题误归类为个人信息字段。
      if (hasSingleEditableControl
        && !container.querySelector?.('input[type="radio"],input[type="checkbox"]')) {
        labels.push(textOf(container))
      }
      labels.push(norm(container.getAttribute?.('aria-label') || container.getAttribute?.('title')))
    }
    labels.push(norm(el?.getAttribute?.('aria-label') || el?.getAttribute?.('title') || el?.getAttribute?.('name')))
    return [...new Set(labels.filter(Boolean))]
  }
  const PERSONAL = /(姓名|名字|name|部门|单位|公司|机构|企业|员工|职工|工号|员工编号|职工号|学号|班级|身份证|证件|手机|电话|邮箱|email|地址|岗位|职务|所属组织)/i
  const questionNumberPattern = new RegExp(personalChoiceRuntime.questionNumberSource)
  const personalChoicePatterns = personalChoiceRuntime.specs.map(spec => ({
    label: spec.label,
    pattern: new RegExp('^' + personalChoiceRuntime.prefixSource + spec.termSource + personalChoiceRuntime.suffixSource + '$', 'i'),
  }))
  const personalChoiceLabel = value => {
    const label = norm(value).replace(questionNumberPattern, '')
    return personalChoicePatterns.find(item => item.pattern.test(label))?.label || ''
  }
  const allControls = [...document.querySelectorAll('input,textarea,select,[contenteditable="true"]')].filter(editable)
  const candidates = []
  for (const control of allControls) {
    const labels = associatedLabels(control)
    const label = labels.filter(value => PERSONAL.test(value)).sort((left, right) => left.length - right.length)[0] || ''
    if (!label) continue
    const container = control.closest?.('.field,.ui-field-contain,.fieldcontain,[data-field],[data-question]')
    const required = control.required === true
      || control.getAttribute?.('aria-required') === 'true'
      || container?.getAttribute?.('req') === '1'
      || container?.getAttribute?.('data-required') === 'true'
      || /(^|\\s|[（(])\\*|必填|required/i.test(labels.join(' '))
    const completed = norm('value' in control ? control.value : control.textContent).length > 0
    candidates.push({ label, required, completed })
  }
  // radio/checkbox 按字段容器和 name 分组识别。这里只读取静态标签、required 标记与
  // checked 的布尔聚合，不读取或返回任何选项 value/文本，避免个人选择值进入规划上下文。
  const choiceControls = [...document.querySelectorAll('input[type="radio"],input[type="checkbox"]')]
    .filter(el => isVisible(el) && !el.disabled)
  const choiceGroups = []
  for (const control of choiceControls) {
    const container = control.closest?.('.field,.ui-field-contain,.fieldcontain,[data-field],[data-question],fieldset')
    const name = norm(control.getAttribute?.('name'))
    let group = choiceGroups.find(item => item.container === container && item.name === name)
    if (!group) {
      group = { container, name, controls: [] }
      choiceGroups.push(group)
    }
    group.controls.push(control)
  }
  const personalChoiceControls = new Set()
  for (const group of choiceGroups) {
    const labels = []
    const labelNode = group.container?.querySelector?.('.topichtml')
      || group.container?.querySelector?.('.field-label')
      || group.container?.querySelector?.('.ui-field-contain-label,legend,[data-field-label]')
    if (labelNode) labels.push(staticChoiceLabel(labelNode))
    labels.push(norm(group.container?.getAttribute?.('aria-label') || group.container?.getAttribute?.('title')))
    labels.push(group.name)
    const label = labels.map(personalChoiceLabel).find(Boolean) || ''
    if (!label) continue
    for (const control of group.controls) personalChoiceControls.add(control)
    const required = group.controls.some(control => control.required === true
      || control.getAttribute?.('aria-required') === 'true')
      || group.container?.getAttribute?.('req') === '1'
      || group.container?.getAttribute?.('data-required') === 'true'
      || /(^|\\s|[（(])\\*|必填|required/i.test(labels.join(' '))
    const completed = group.controls.some(control => control.checked === true)
    candidates.push({ label, required, completed })
  }
  const hasChoiceAnswerControl = choiceControls.some(el => !personalChoiceControls.has(el))
  const isTextAnswerControl = control => {
    const container = control.closest?.('.question,.question-item,.topic,.survey-question,fieldset,[data-question],[data-question-id],[data-field-type],.field,.ui-field-contain')
    if (!container) return false
    const context = textOf(container)
    const personalContext = PERSONAL.test(associatedLabels(control).join(' ') + ' ' + context)
    return !personalContext && /(?:第\\s*\\d+\\s*题|^\\s*\\d+\\s*[.、．]|填空|简答|问答|答案|题目|question)/i.test(context)
  }
  const answerControl = hasChoiceAnswerControl || allControls.some(isTextAnswerControl)
  const progressText = /^(?:(?:保存|提交)?(?:并)?(?:进入)?下一(?:页|题|步)|继续(?:答题|考试|填写)?|开始(?:答题|考试|测验|问卷)|进入(?:答题页?|考试|问卷))(?:\\s*[>›»→])?$/
  const progressControls = [...document.querySelectorAll('a,button,input[type="button"],input[type="submit"],[role="button"]')]
  const hasProgressAction = progressControls.some(el => {
    if (!isVisible(el) || el.disabled || el.getAttribute?.('aria-disabled') === 'true') return false
    const label = norm(el.tagName === 'INPUT'
      ? el.value
      : (el.textContent || el.getAttribute?.('aria-label') || el.getAttribute?.('title')))
    return progressText.test(label)
  })
  // 某些 WJX 前置页不声明 required。只有路由明确启用该规则，且当前没有可写答案
  // 控件、同时存在个人信息输入项和推进按钮时，才把未完成信息提升为前置必填项。
  const inferRequiredFromProgress = arg?.inferRequiredFromProgress === true
    && !answerControl
    && hasProgressAction
    && candidates.length > 0
  const effectiveCandidates = candidates.map(candidate => ({
    ...candidate,
    required: candidate.required || inferRequiredFromProgress,
  }))
  const pendingRequired = effectiveCandidates.some(candidate => candidate.required && !candidate.completed)
  const state = answerControl
    ? 'available'
    : (hasProgressAction && pendingRequired ? 'unavailable_with_progress' : 'unknown')
  return {
    candidates: effectiveCandidates.slice(0, 12),
    answerSurface: { state, hasProgressAction },
  }
})(arg)`;export async function discoverPagePersonalInfoFact({browser,gatePolicy}){const normalizedGatePolicy=normalizePersonalInfoGatePolicy(gatePolicy);const raw=readBrowserEvaluateData(await browser.evaluate(PERSONAL_INFO_FACT_EXPRESSION,{inferRequiredFromProgress:normalizedGatePolicy==="profile_inputs_with_progress"},{useMainWorld:true}));return normalizePagePersonalInfoFact(raw)}export function normalizePagePersonalInfoFact(value){const rawCandidates=Array.isArray(value?.candidates)?value.candidates:[];const candidates=[];for(const item of rawCandidates){const label=normalizeLabel(item?.label);if(!label)continue;candidates.push(Object.freeze({ref:`profile_${candidates.length+1}`,label,required:item?.required===true,completed:item?.completed===true}))}const state=["available","unavailable_with_progress","unknown"].includes(value?.answerSurface?.state)?value.answerSurface.state:"unknown";return Object.freeze({candidates:Object.freeze(candidates),answerSurface:Object.freeze({state,hasProgressAction:value?.answerSurface?.hasProgressAction===true})})}export function defaultPagePersonalInfoFact(){return Object.freeze({candidates:Object.freeze([]),answerSurface:Object.freeze({state:"unknown",hasProgressAction:false})})}export function normalizePersonalInfoHandling(value,pageFact=defaultPagePersonalInfoFact()){if(!value||typeof value!=="object"||!PERSONAL_INFO_HANDLINGS.has(value.handling)||!Array.isArray(value.candidateRefs)){throw workflowError("PLANNER_OUTPUT_INVALID","任务意图解析未返回有效的个人信息处理方式")}const refs=new Set(pageFact.candidates.map((candidate)=>candidate.ref));const candidateRefs=[];for(const ref of value.candidateRefs){if(typeof ref!=="string"||!refs.has(ref)||candidateRefs.includes(ref)){throw workflowError("PLANNER_OUTPUT_INVALID","任务意图解析包含无效的个人信息字段")}candidateRefs.push(ref)}const expected=derivePersonalInfoHandling(pageFact);if(value.handling!==expected.handling||candidateRefs.length!==expected.candidateRefs.length||candidateRefs.some((ref,index)=>ref!==expected.candidateRefs[index])){throw workflowError("PLANNER_OUTPUT_INVALID","任务意图解析未完整覆盖待处理个人信息字段")}return Object.freeze({handling:value.handling,candidateRefs:Object.freeze(candidateRefs)})}export function derivePersonalInfoHandling(pageFact=defaultPagePersonalInfoFact()){const candidates=Array.isArray(pageFact?.candidates)?pageFact.candidates:[];const pending=candidates.filter((candidate)=>candidate?.completed!==true);const pendingRequired=pending.filter((candidate)=>candidate?.required===true);if(pageFact?.answerSurface?.state==="unavailable_with_progress"&&pendingRequired.length>0){return Object.freeze({handling:"clarify_before_answers",candidateRefs:Object.freeze(pendingRequired.map((candidate)=>candidate.ref))})}if(pending.length>0){return Object.freeze({handling:"remind_after_answers",candidateRefs:Object.freeze(pending.map((candidate)=>candidate.ref))})}return Object.freeze({handling:"none",candidateRefs:Object.freeze([])})}export async function ensurePersonalInfoPrerequisite({ctx,browser,taskPlan,completionPolicy,gatePolicy,waitPolicy}){const planned=taskPlan?.personalInfo;if(planned?.handling!=="clarify_before_answers")return;return await ensurePlannedPersonalInfoPrerequisite({ctx,browser,planned,initialFact:await discoverPagePersonalInfoFact({browser,gatePolicy}),completionPolicy,gatePolicy,waitPolicy})}export function pagePersonalInfoRequiresClarification(personalInfo){return personalInfo?.answerSurface?.state==="unavailable_with_progress"&&personalInfo.candidates?.some((candidate)=>candidate.required&&!candidate.completed)===true}export async function ensurePagePersonalInfoPrerequisite({ctx,browser,personalInfo,completionPolicy,gatePolicy,waitPolicy}){if(!pagePersonalInfoRequiresClarification(personalInfo))return personalInfo;const planned={handling:"clarify_before_answers",candidates:personalInfo.candidates.filter((candidate)=>candidate.required&&!candidate.completed).map((candidate)=>({ref:candidate.ref,label:candidate.label,required:true}))};return await ensurePlannedPersonalInfoPrerequisite({ctx,browser,planned,initialFact:personalInfo,completionPolicy,gatePolicy,waitPolicy})}async function ensurePlannedPersonalInfoPrerequisite({ctx,browser,planned,initialFact,completionPolicy,gatePolicy,waitPolicy}){let fact=initialFact;const normalizedCompletionPolicy=normalizePersonalInfoCompletionPolicy(completionPolicy);const requiresVisibleAnswerSurface=normalizedCompletionPolicy==="visible_answer_surface"&&fact.answerSurface.state==="unavailable_with_progress";while(true){const pending=pendingPlannedCandidates(planned,fact);if(pending.length===0&&(!requiresVisibleAnswerSurface||fact.answerSurface.state==="available")){return fact}if(pending.length>0){const decision=await askUserToFillPersonalInfo(ctx,pending.map((candidate)=>candidate.label),{requiresVisibleAnswerSurface});if(decision!=="confirm")throwPersonalInfoRequired(pending)}else{ctx?.traceLog?.info?.("form-batch personal info progress clarification repeated",{answerSurface:fact.answerSurface.state,hasProgressAction:fact.answerSurface.hasProgressAction});const decision=await askUserToEnterAnswerPage(ctx);if(decision!=="confirm")throwPersonalInfoProgressRequired()}fact=await waitForPersonalInfoSettlement({ctx,browser,planned,requiresVisibleAnswerSurface,gatePolicy,waitPolicy})}}export function personalInfoUserInputRequirements(taskPlan){const planned=taskPlan?.personalInfo;if(planned?.handling!=="remind_after_answers"||!Array.isArray(planned.candidates))return;const fieldLabels=planned.candidates.map((candidate)=>normalizeLabel(candidate?.label)).filter(Boolean);return fieldLabels.length>0?Object.freeze({status:"pending",fieldLabels:Object.freeze([...new Set(fieldLabels)])}):undefined}function pendingPlannedCandidates(planned,fact){const latestByRef=new Map(fact.candidates.map((candidate)=>[candidate.ref,candidate]));return(planned.candidates||[]).filter((candidate)=>{const current=latestByRef.get(candidate?.ref);return current?.required===true&&current.completed!==true})}async function askUserToFillPersonalInfo(ctx,labels,{requiresVisibleAnswerSurface}){if(typeof ctx?.invoke!=="function")return"skip";const action=requiresVisibleAnswerSurface?"，并点击页面的“下一页”“下一题”或“开始答题”等推进按钮。进入答题页后点击确认":"。填写完成后点击确认";const result=await askUser(ctx,{questions:[{header:"填写个人信息",question:`请先在页面填写：${labels.join("、")}${action}；如暂不填写，本次任务将停止。`,options:[{label:"我已填写完成"},{label:"暂不填写"}]}]});const value=Object.values(result?.answers||{})[0];const text=readInteractionAnswerText(value);return/我已填写完成/.test(text)&&!/暂不填写|不填写|取消/.test(text)?"confirm":"skip"}async function askUserToEnterAnswerPage(ctx){if(typeof ctx?.invoke!=="function")return"skip";const result=await askUser(ctx,{questions:[{header:"进入答题页面",question:"个人信息已填写，但页面尚未进入答题页。请点击页面的“下一页”“下一题”或“开始答题”等推进按钮，进入答题页后点击确认；如暂不继续，本次任务将停止。",options:[{label:"我已进入答题页"},{label:"暂不继续"}]}]});const text=readInteractionAnswerText(Object.values(result?.answers||{})[0]);return/我已进入答题页/.test(text)&&!/暂不继续|取消/.test(text)?"confirm":"skip"}async function waitForPersonalInfoSettlement({ctx,browser,planned,requiresVisibleAnswerSurface,gatePolicy,waitPolicy}){const timeoutMs=normalizeWaitDuration(waitPolicy?.timeoutMs,PERSONAL_INFO_PROGRESS_SETTLE_TIMEOUT_MS);const pollIntervalMs=normalizeWaitDuration(waitPolicy?.pollIntervalMs,PERSONAL_INFO_PROGRESS_POLL_INTERVAL_MS);const startedAt=Date.now();let attemptCount=0;let fact;while(true){fact=await discoverPagePersonalInfoFact({browser,gatePolicy});attemptCount+=1;const pendingCount=pendingPlannedCandidates(planned,fact).length;const settled=pendingCount===0&&(!requiresVisibleAnswerSurface||fact.answerSurface.state==="available");const shouldWaitForProgress=pendingCount===0&&requiresVisibleAnswerSurface&&fact.answerSurface.state!=="available";if(settled||!shouldWaitForProgress||Date.now()-startedAt>=timeoutMs){ctx?.traceLog?.info?.("form-batch personal info page settlement checked",{attemptCount,elapsedMs:Date.now()-startedAt,pendingCount,answerSurface:fact.answerSurface.state,settled});return fact}await sleep(Math.min(pollIntervalMs,Math.max(0,timeoutMs-(Date.now()-startedAt))))}}function normalizePersonalInfoCompletionPolicy(value){return PERSONAL_INFO_COMPLETION_POLICIES.has(value)?value:"visible_answer_surface"}function normalizePersonalInfoGatePolicy(value){return PERSONAL_INFO_GATE_POLICIES.has(value)?value:"markup_required"}function normalizeWaitDuration(value,fallback){return Number.isFinite(value)&&value>=0?Math.floor(value):fallback}function readInteractionAnswerText(value){return typeof value==="string"?value:value&&typeof value==="object"?String(value.label??value.value??value.answer??value.text??""):""}function sleep(ms){return new Promise((resolve)=>setTimeout(resolve,ms))}function throwPersonalInfoRequired(candidates){const labels=candidates.map((candidate)=>candidate.label).join("、")||"页面必填个人信息";throw workflowError("PERSONAL_INFO_INPUT_REQUIRED",`请先在页面填写：${labels}。填写完成后重新继续答题。`)}function throwPersonalInfoProgressRequired(){throw workflowError("PERSONAL_INFO_INPUT_REQUIRED","当前任务已停止。请点击页面的“下一页”“下一题”或“开始答题”等推进按钮，进入答题页面后重新继续答题。")}function normalizeLabel(value){const text=String(value||"").replace(/\u00a0/g," ").replace(/\s+/g," ").replace(/^[*＊\s]+|[:：\s]+$/g,"").trim();const personalChoiceLabel=normalizePersonalChoiceLabel(text);if(personalChoiceLabel)return personalChoiceLabel;return SAFE_PERSONAL_FIELD_LABELS.find(([pattern])=>pattern.test(text))?.[1]||""}