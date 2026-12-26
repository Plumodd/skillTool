import{readBrowserEvaluateData}from"../../utils/browser.mjs";import{createFieldId,makeFingerprint,normalizeText,optionKeyFromIndex,workflowError}from"../../utils/schema.mjs";export async function extractGenericProfileSchema({ctx,browser,page,pageKind,profile,source,validateDomTargets}){const result=readBrowserEvaluateData(await browser.evaluate(GENERIC_CONFIGURED_SCHEMA_EXTRACT_EXPRESSION,{profile:{id:profile.id,...profile.config}},{useMainWorld:true}));if(!result?.ok||!Array.isArray(result.fields)||result.fields.length===0){ctx?.traceLog?.warn?.("form-batch generic configured schema extraction skipped",{profileId:profile.id,source,pageUrl:page?.url,reason:result?.reason||"empty_fields",errors:result?.errors?.slice?.(0,4)});return}const schema=normalizeGenericProfileSchema({page,pageKind,profile,title:result.title,fields:result.fields});await validateDomTargets({browser,schema});ctx?.traceLog?.info?.("form-batch generic configured schema extracted",{profileId:profile.id,source,pageUrl:page?.url,fieldCount:schema.fields.length,displayNoSample:schema.fields.slice(0,10).map((field)=>field.displayNo)});return schema}function normalizeGenericProfileSchema({page,pageKind,profile,title,fields}){const seen=new Set;const schemaFields=fields.map((field,index)=>{const displayNo=Number.isFinite(Number(field?.displayNo))?Number(field.displayNo):index+1;const type=normalizeProfileFieldType(field?.type);const fieldKey=normalizeText(field?.key||field?.id||`${profile.id}:q${displayNo}`);const fieldId=createFieldId("generic",fieldKey||`${profile.id}:q${displayNo}`);if(seen.has(fieldId)){const error=workflowError("GENERIC_ANSWER_SCHEMA_MISMATCH","通用站点配置抽取到重复题目");error.details={profileId:profile.id,fieldId,displayNo};throw error}seen.add(fieldId);const options=normalizeProfileOptions(field?.options);const domTargets=normalizeProfileDomTargets(field?.domTargets,{fieldId,type,options});const normalized={id:fieldKey,fieldId,displayNo,type,title:normalizeText(field?.title||`第 ${displayNo} 题`),...options.length?{options}:{},domTargets,visible:field?.visible!==false,source:`generic_site_profile:${profile.id}`,siteProfile:profile.id};return{...normalized,fingerprint:makeFingerprint(["generic_site_profile",profile.id,type,displayNo,normalized.title,options.map((option)=>`${option.label}:${option.value}:${option.text}`).join("|")])}});return{platform:"generic",siteProfile:profile.id,pageKind:pageKind||"generic_question_set",title:normalizeText(title||page?.title||profile.title||"题集"),url:page?.url||"",fields:schemaFields}}function normalizeProfileFieldType(type){const normalized=normalizeText(type);return["single","multiple","judge","fill_blank","short_text","long_text","code"].includes(normalized)?normalized:"short_text"}function normalizeProfileOptions(options){return(Array.isArray(options)?options:[]).map((option,index)=>{const label=normalizeText(option?.label)||optionKeyFromIndex(index);return{label,value:normalizeText(option?.value)||label,text:normalizeText(option?.text)||label}})}function normalizeProfileDomTargets(domTargets,{fieldId,type,options}){return(Array.isArray(domTargets)?domTargets:[]).map((target,index)=>({kind:normalizeText(target?.kind)||(["single","multiple","judge"].includes(type)?"option":"text"),fieldId,selector:normalizeText(target?.selector),questionSelector:normalizeText(target?.questionSelector),domName:normalizeText(target?.domName),value:normalizeText(target?.value)||options[index]?.value||options[index]?.label||"",label:normalizeText(target?.label)||options[index]?.label||"",text:normalizeText(target?.text)||options[index]?.text||""}))}export const GENERIC_CONFIGURED_SCHEMA_EXTRACT_EXPRESSION=`((arg) => {
  const profile = arg?.profile || {}
  const norm = value => String(value ?? '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim()
  const cssEscape = value => {
    const text = String(value ?? '')
    if (globalThis.CSS?.escape) return globalThis.CSS.escape(text)
    return text.replace(/[^a-zA-Z0-9_-]/g, char => '\\\\' + char)
  }
  const attrEscape = value => String(value ?? '').replace(/\\\\/g, '\\\\\\\\').replace(/"/g, '\\\\"')
  const qsa = (root, selector) => {
    if (!selector) return []
    try { return [...root.querySelectorAll(selector)] } catch { return [] }
  }
  const firstExistingRoot = selectors => {
    for (const selector of Array.isArray(selectors) ? selectors : []) {
      const node = document.querySelector(selector)
      if (node) return node
    }
    return document
  }
  const selectorPart = el => {
    const tag = String(el?.tagName || '').toLowerCase()
    if (!tag) return ''
    if (el.id) return '#' + cssEscape(el.id)
    let index = 1
    let prev = el.previousElementSibling
    while (prev) {
      if (String(prev.tagName || '').toLowerCase() === tag) index += 1
      prev = prev.previousElementSibling
    }
    return tag + ':nth-of-type(' + index + ')'
  }
  const selectorFor = el => {
    const parts = []
    let current = el
    while (current && current.nodeType === 1 && current !== document) {
      const part = selectorPart(current)
      if (!part) break
      parts.unshift(part)
      if (current.id) break
      current = current.parentElement
      if (current === document.documentElement) {
        parts.unshift(selectorPart(current))
        break
      }
    }
    return parts.join(' > ')
  }
  const unique = values => [...new Set(values.filter(Boolean))]
  const collect = (root, selector) => unique(qsa(root, selector))
  const inferTypeFromText = value => {
    const text = norm(value)
    if (/多选/.test(text)) return 'multiple'
    if (/判断|是非|正确|错误|对错/.test(text)) return 'judge'
    if (/单选|选择/.test(text)) return 'single'
    return ''
  }
  const parseOptionLabel = (labelText, input, index) => {
    const value = norm(input?.value || input?.getAttribute?.('value'))
    const match = norm(labelText).match(/^([A-Z])\\s*[\\.．、:：]\\s*(.*)$/i)
    const label = norm(value || match?.[1] || String.fromCharCode(65 + index)).toUpperCase()
    return {
      label,
      value: norm(value || label),
      text: norm(match?.[2] || labelText).replace(/^([A-Z])\\s*[\\.．、:：]\\s*/i, ''),
    }
  }
  const inferItemType = (sectionType, inputs, options) => {
    if (inputs.some(input => String(input?.type || '').toLowerCase() === 'checkbox')) return 'multiple'
    if (sectionType) return sectionType
    const optionText = options.map(option => option.text).join(' ')
    if (options.length === 2 && /正确|错误|对|错|是|否/.test(optionText)) return 'judge'
    return 'single'
  }
  const root = firstExistingRoot(profile.rootSelectors)
  const sections = unique((profile.sectionSelectors || []).flatMap(selector => qsa(root, selector)))
  const effectiveSections = sections.length ? sections : [root]
  const fields = []
  const errors = []
  let displayNo = 0
  for (const section of effectiveSections) {
    const sectionTitle = norm(section.querySelector?.(profile.sectionTitleSelector || '')?.textContent || '')
    const sectionType = inferTypeFromText(sectionTitle)
    const lists = collect(section, profile.questionListSelector || '')
    const effectiveLists = lists.length ? lists : [section]
    for (const list of effectiveLists) {
      let items = collect(list, profile.questionItemSelector || '')
      if (items.length === 0) items = collect(list, 'li')
      for (const item of items) {
        const labels = collect(item, profile.optionLabelSelector || 'label')
          .map(labelEl => ({ labelEl, input: labelEl.querySelector?.(profile.inputSelector || 'input') }))
          .filter(entry => entry.input)
        if (labels.length === 0) continue
        const titleEl = item.querySelector?.(profile.titleSelector || '')
        const rawTitle = norm(titleEl?.textContent || '')
        const numberText = norm(item.querySelector?.(profile.numberSelector || '')?.textContent || '')
        const title = norm(rawTitle.replace(numberText, '').replace(/^\\d+\\s*[\\.．、]\\s*/, ''))
        if (!title) {
          errors.push({ reason: 'missing_title' })
          continue
        }
        const questionSelector = selectorFor(item)
        if (!questionSelector) {
          errors.push({ reason: 'missing_question_selector', title })
          continue
        }
        const inputs = labels.map(entry => entry.input)
        const options = labels.map((entry, index) => parseOptionLabel(entry.labelEl.textContent, entry.input, index))
        const type = inferItemType(sectionType, inputs, options)
        displayNo += 1
        fields.push({
          key: (profile.id || 'rule') + ':q' + displayNo,
          displayNo,
          type,
          title,
          options,
          domTargets: options.map((option, index) => ({
            kind: 'option',
            questionSelector,
            selector: options[index].value ? 'input[value="' + attrEscape(options[index].value) + '"]' : (profile.inputSelector || 'input'),
            value: option.value,
            label: option.label,
            text: option.text,
          })),
        })
      }
    }
  }
  return {
    ok: fields.length > 0,
    title: norm(document.title),
    fields,
    ...(fields.length ? {} : { reason: 'no_question_items', errors: errors.slice(0, 8) }),
  }
})(arg)`;