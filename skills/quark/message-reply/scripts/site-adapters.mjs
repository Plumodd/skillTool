import{browserActionFailed,fail,isCancellation,normalizeComposerText,normalizeMessageText}from"./utils.mjs";const MESSAGES_PER_ROLE=20;const BILIBILI_INSPECTION_EXPRESSION=`(() => {
  const visible = el => {
    const rect = el.getBoundingClientRect()
    const style = getComputedStyle(el)
    return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden'
  }
  const readText = el => (el.innerText || el.textContent || '').trim()
  const firstVisible = selectors => selectors
    .flatMap(selector => Array.from(document.querySelectorAll(selector)))
    .find(visible)
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }

  const title = firstVisible([
    '[class*="_ContactName_"]',
  ])
  const composer = firstVisible([
    '.msb-textarea [contenteditable=true]',
    '[class*="_MessageSendBox__Textarea_"] [contenteditable=true]',
    '.msb-textarea',
    '[class*="_MessageSendBox__Textarea_"]',
  ])
  const sendButton = firstVisible([
    '[class*="_MessageSendBox__SendBtn_"]',
  ])
  const messagePane = document.querySelector('[class*="_MessageList_"]') || composer?.parentElement
  const paneRect = messagePane?.getBoundingClientRect()
  const paneCenterX = paneRect ? paneRect.left + paneRect.width / 2 : innerWidth / 2
  // B 站消息列表为 column-reverse 布局：DOM 头部才是最新消息。统一按“最新在前”选取，最后恢复时间正序。
  const newestFirst = !!messagePane && getComputedStyle(messagePane).flexDirection.includes('reverse')
  const domOrdered = Array.from(document.querySelectorAll('[class*="_Msg_"]'))
    .filter(el => Array.from(el.classList).some(token => /^_Msg_[a-z0-9]+_\\d+$/i.test(token)))
    .filter(visible)
  // _MsgIsMe_ 修饰类是 B 站标记自家消息的权威依据；仅当整页消息都缺失该类（如站点改版）时才退化坐标判定。
  const isMeClassAvailable = domOrdered.some(el => Array.from(el.classList).some(token => token.startsWith('_MsgIsMe_')))
  const messages = (newestFirst ? domOrdered : [...domOrdered].reverse())
    .map(el => {
      const bubble = el.querySelector('[class*="_MsgText__Content_"]') || el.querySelector('[class*="_Msg__Content_"]') || el
      const bubbleRect = bubble.getBoundingClientRect()
      const explicitSelf = Array.from(el.classList).some(token => token.startsWith('_MsgIsMe_'))
      const bubbleCenterX = bubbleRect.left + bubbleRect.width / 2
      // 宽卡片（视频/图片）气泡中心接近面板中线，坐标判定会误判归属；class 体系有效时只信 class。
      const role = isMeClassAvailable
        ? (explicitSelf ? 'self' : 'opponent')
        : (Number.isFinite(bubbleCenterX) && bubbleCenterX > paneCenterX ? 'self' : 'opponent')
      return {
        role,
        text: readText(bubble).slice(0, 500),
      }
    })
    .filter(message => message.text)
    .reduce((selected, message) => {
      const count = selected.filter(item => item.role === message.role).length
      if (count < ${MESSAGES_PER_ROLE}) selected.push(message)
      return selected
    }, [])
    .reverse()
  const editable = composer?.matches?.('[contenteditable=true]') ? composer : composer?.querySelector?.('[contenteditable=true]')
  return {
    host: location.hostname,
    chatTitle: title ? readText(title) : document.title,
    conversationKey: location.hash.match(/^#\\/whisper\\/(mid\\d+)/)?.[1] || '',
    messages,
    composer: centerPoint(composer),
    composerText: editable ? readText(editable) : '',
    sendButton: sendButton
      ? {
          ...centerPoint(sendButton),
          disabled: Array.from(sendButton.classList).some(token => token.includes('_IsDisabled_'))
            || sendButton.getAttribute('aria-disabled') === 'true',
        }
      : null,
  }
})()`;function createAliImInspectionExpression(documentExpression){return`(() => {
  const document = ${documentExpression}
  const view = document.defaultView
  const readText = el => (el?.innerText || el?.textContent || '').trim()
  const active = document.querySelector('.conversation-item.active')
  const headerTitle = document.querySelector('.conversation-header > .go-shop-container')
    || document.querySelector('.conversation-header > div:not([class])')
  const headerTitleText = Array.from(headerTitle?.childNodes || [])
    .find(node => node.nodeType === 3)?.textContent?.trim() || ''
  const chatTitle = readText(active?.querySelector('.name')) || headerTitleText
  // 虚拟滚动下未渲染的历史消息不在 DOM：逐屏下扫把所有已渲染条目收进 Map（时间+正文去重，
  // 插入顺序即时间正序），最后回到底部。单屏内容一轮即止。
  // .rc-scrollbars-container 是 overflow:hidden 的不可滚外壳，真实滚动元素是其子级 .rc-scrollbars-view。
  const scroller = document.querySelector('.message-list .rc-scrollbars-view')
    || document.querySelector('.message-list .rc-scrollbars-container')
    || document.querySelector('.message-list')
  const collected = new Map()
  if (scroller) {
    const step = Math.max(scroller.clientHeight || 300, 100)
    for (let pos = 0; pos <= scroller.scrollHeight; pos += step) {
      scroller.scrollTop = pos
      for (const el of document.querySelectorAll('.message-list .message-item')) {
        const content = el.querySelector('.content') || el
        const text = readText(content).slice(0, 500)
        if (!text) continue
        const key = (el.querySelector('.time')?.textContent || '') + '\x01' + text
        if (!collected.has(key)) {
          collected.set(key, { role: el.classList.contains('self') ? 'self' : 'opponent', text })
        }
      }
    }
    scroller.scrollTop = scroller.scrollHeight
  }
  const items = [...collected.values()]
    .reverse()
    .reduce((selected, message) => {
      const count = selected.filter(item => item.role === message.role).length
      if (count < ${MESSAGES_PER_ROLE}) selected.push(message)
      return selected
    }, [])
    .reverse()
  const composer = document.querySelector('.ww_input pre.edit[contenteditable="true"]')
  const sendButton = Array.from(document.querySelectorAll('button'))
    .find(button => readText(button) === '发送') || document.querySelector('.send-btn')
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }
  return {
    host: view.location.hostname,
    chatTitle,
    conversationKey: active?.id || '',
    messages: items,
    composer: centerPoint(composer),
    composerText: composer ? readText(composer) : '',
    // 发送按钮在空输入时不 disabled，草稿探测只认输入框文本。
    sendButton: sendButton ? { ...centerPoint(sendButton), disabled: sendButton.disabled } : null,
  }
})()`}const TAOBAO_INSPECTION_EXPRESSION=createAliImInspectionExpression("globalThis.document");const TAOBAO_IFRAME_INSPECTION_EXPRESSION=createAliImInspectionExpression("el.ownerDocument");const ALIBABA_INSPECTION_EXPRESSION=createAliImInspectionExpression("globalThis.document");const ALIBABA_IFRAME_INSPECTION_EXPRESSION=createAliImInspectionExpression("el.ownerDocument");const VIP_INSPECTION_EXPRESSION=`(() => {
  const readText = el => (el?.innerText || el?.textContent || '').replace(/\\s+/g, ' ').trim()
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }

  const title = document.querySelector('.header__title')
  const items = Array.from(document.querySelectorAll('.message-item-wrap.chat-list-item'))
  const ended = readText(items.at(-1)?.querySelector('.tips-wrap .notice, .system-tips__tips'))
    .includes('会话已结束')
  const messages = items
    .map(el => {
      if (el.querySelector('.timeline, .evaluation-title, .tips-wrap')) return null
      const container = el.querySelector('.base-container')
      if (!container || container.classList.contains('custom')) return null
      const role = container.classList.contains('align-right')
        ? 'self'
        : (container.classList.contains('has-avatar') ? 'opponent' : '')
      if (!role) return null
      const content = container.querySelector('.text') || container.querySelector('.p-html-inner')
      const productTitle = container.querySelector('.product-card-container .goods__title')
      const text = content ? readText(content) : (productTitle ? '商品：' + readText(productTitle) : '')
      return text ? { role, text: text.slice(0, 500) } : null
    })
    .filter(Boolean)
    .reverse()
    .reduce((selected, message) => {
      const count = selected.filter(item => item.role === message.role).length
      if (count < ${MESSAGES_PER_ROLE}) selected.push(message)
      return selected
    }, [])
    .reverse()
  const composer = document.querySelector('textarea.ct-toolbar__text-field[placeholder="我想说"]')
  const chatTitle = readText(title)
  return {
    host: location.hostname,
    chatTitle,
    conversationKey: ended ? '' : [chatTitle, location.pathname, location.search].join('|'),
    messages,
    composer: centerPoint(composer),
    composerText: composer ? composer.value.trim() : '',
    sendButton: null,
  }
})()`;const BOSS_CONVERSATION_KEY=`(row => {
  const parts = Array.from(row?.querySelectorAll('.name-box > span') || [])
    .map(el => (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim())
  const avatar = row?.querySelector('img.image-circle')?.src || ''
  return parts[0] && (parts.slice(1).some(Boolean) || avatar)
    ? JSON.stringify([...parts, avatar]) : ''
})`;const BOSS_INSPECTION_EXPRESSION=`(() => {
  const readText = el => (el?.innerText || el?.textContent || '').replace(/\\s+/g, ' ').trim()
  const readComposerText = el => {
    let text = ''
    const visit = node => {
      if (node.nodeType === 3) {
        text += node.nodeValue || ''
        return
      }
      if (node.nodeName === 'BR') {
        text += '\\n'
        return
      }
      const block = node !== el && /^(DIV|P|LI)$/.test(node.nodeName)
      if (block && text && !text.endsWith('\\n')) text += '\\n'
      for (const child of node.childNodes || []) visit(child)
      if (block && !text.endsWith('\\n')) text += '\\n'
    }
    if (el) visit(el)
    return text.trim()
  }
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }

  const selected = document.querySelector('.friend-content.selected')
  const identityParts = Array.from(selected?.querySelectorAll('.name-box > span') || [])
    .map(readText)
    .filter(Boolean)
  const name = readText(document.querySelector('.top-info-content .name-content .name-text')) || identityParts[0] || ''
  const company = identityParts[1] || ''
  const roleTitle = identityParts[2] || readText(document.querySelector('.top-info-content .base-title'))
  const position = readText(document.querySelector('.top-info-content .position-name'))
  const avatar = selected?.querySelector('img.image-circle')?.src || ''
  const avatarKey = /^https?:\\/\\//i.test(avatar) ? avatar : ''
  const messages = Array.from(document.querySelectorAll('.chat-record .message-item'))
    .map(el => {
      if (el.querySelector('.message-card-wrap')) return null
      const role = el.classList.contains('item-myself')
        ? 'self'
        : (el.classList.contains('item-friend') ? 'opponent' : '')
      const text = readText(el.querySelector('.text-content')).slice(0, 500)
      return role && text ? { role, text } : null
    })
    .filter(Boolean)
    .reverse()
    .reduce((selectedMessages, message) => {
      const count = selectedMessages.filter(item => item.role === message.role).length
      if (count < ${MESSAGES_PER_ROLE}) selectedMessages.push(message)
      return selectedMessages
    }, [])
    .reverse()
  const composer = document.querySelector('#chat-input.chat-input[contenteditable="true"]')
  const sendButton = document.querySelector('button.btn-send')
  return {
    host: location.hostname,
    chatTitle: [name, company, roleTitle].filter(Boolean).join(' / '),
    // 选择阶段使用列表可见身份，发送阶段仍保留详情页职位等原有身份约束。
    selectionKey: ${BOSS_CONVERSATION_KEY}(selected),
    conversationKey: selected
      ? [name, company, roleTitle, position, avatarKey].filter(Boolean).join('|')
      : '',
    messages,
    composer: centerPoint(composer),
    composerText: readComposerText(composer),
    sendButton: sendButton
      ? {
          ...centerPoint(sendButton),
          disabled: sendButton.disabled
            || sendButton.classList.contains('disabled')
            || sendButton.getAttribute('aria-disabled') === 'true',
        }
      : null,
  }
})()`;const BILIBILI_LIST_INSPECTION_EXPRESSION=`(() => {
  const visible = el => {
    const rect = el.getBoundingClientRect()
    const style = getComputedStyle(el)
    return rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden'
  }
  const readText = el => (el.innerText || el.textContent || '').trim()
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }
  const matched = [...new Set(Array.from(document.querySelectorAll(
    '[class*="_SessionItem_"], [class*="_ConversationItem_"], [class*="_ContactItem_"]',
  )))]
  const items = matched
    .filter(el => visible(el) && !matched.some(other => other !== el && other.contains(el)))
    .map(el => {
      const whisperLink = el.querySelector('a[href*="#/whisper/mid"]')
      const badge = el.querySelector('[class*="_Unread_"], [class*="_Badge_"], [class*="_BadgeDot_"], [class*="_RedPoint_"], [class*="_NotificationDot_"]')
      const point = centerPoint(el)
      return {
        conversationKey: (whisperLink?.hash || el.getAttribute('data-mid') || '').match(/mid\\d+/)?.[0] || '',
        title: readText(el.querySelector('[class*="_ContactName_"], [class*="_SessionItemName_"], [class*="_Name_"]'))
          || readText(el).split('\\n')[0] || '',
        hasUnread: !!badge,
        x: point?.x ?? null,
        y: point?.y ?? null,
      }
    })
    .filter(item => item.title || item.conversationKey)
  return { host: location.hostname, items }
})()`;function createAliImListExpression(documentExpression){return`(() => {
  const document = ${documentExpression}
  const view = document.defaultView
  const readText = el => (el?.innerText || el?.textContent || '').trim()
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }
  const items = Array.from(document.querySelectorAll('.conversation-item'))
    .map(el => {
      const point = centerPoint(el)
      return {
        conversationKey: el.id || '',
        title: readText(el.querySelector('.name')) || readText(el).slice(0, 40),
        hasUnread: !!el.querySelector('[class*="unread" i], [class*="badge" i]'),
        x: point?.x ?? null,
        y: point?.y ?? null,
      }
    })
    .filter(item => item.title || item.conversationKey)
  return { host: view.location.hostname, items }
})()`}const TAOBAO_LIST_INSPECTION_EXPRESSION=createAliImListExpression("globalThis.document");const TAOBAO_IFRAME_LIST_INSPECTION_EXPRESSION=createAliImListExpression("el.ownerDocument");const ALIBABA_LIST_INSPECTION_EXPRESSION=createAliImListExpression("globalThis.document");const ALIBABA_IFRAME_LIST_INSPECTION_EXPRESSION=createAliImListExpression("el.ownerDocument");const BOSS_LIST_INSPECTION_EXPRESSION=`(() => {
  const readText = el => (el?.innerText || el?.textContent || '').replace(/\\s+/g, ' ').trim()
  const centerPoint = el => {
    const rect = el?.getBoundingClientRect()
    return rect ? { x: (rect.left + rect.width / 2) / innerWidth, y: (rect.top + rect.height / 2) / innerHeight } : null
  }
  const items = Array.from(document.querySelectorAll('.friend-content'))
    .map(el => {
      const point = centerPoint(el)
      return {
        conversationKey: ${BOSS_CONVERSATION_KEY}(el),
        title: Array.from(el.querySelectorAll('.name-box > span')).map(readText).filter(Boolean).join(' / '),
        hasUnread: !!el.querySelector('[class*="unread" i], [class*="badge" i], [class*="red-point" i]'),
        x: point?.x ?? null,
        y: point?.y ?? null,
      }
    })
    .filter(item => item.title || item.conversationKey)
  return { host: location.hostname, items }
})()`;const ERROR_MESSAGES={page_not_bound:"未处于支持的消息页面，消息未发送。",unsupported_site:"当前网站不支持消息回复。",wrong_site:"未处于支持的消息页面，消息未发送。",wrong_chat:"未打开可发送的目标会话，消息未发送。",conversation_not_ready:"会话输入框或发送按钮尚未就绪，消息未发送。",chat_changed:"确认期间会话已切换，消息未发送。",document_changed:"确认期间消息页面来源已变化，消息未发送。",target_not_interactable:"无法定位到输入框或发送按钮，消息发送失败，建议网页全屏后重试。",reply_not_inserted:"无法定位到输入框或发送按钮，消息发送失败，建议网页全屏后重试。",read_failed:"读取当前会话失败，消息未发送。",role_ambiguous:"无法判断消息发送方，消息未发送。",conversation_list_unavailable:"未能读取会话列表，消息未发送。",conversation_list_unsupported:"当前站点暂不支持按未读自动选择会话，消息未发送。"};const BILIBILI_SITE={host:"message.bilibili.com",hashIdentifiesPage:true,expression:BILIBILI_INSPECTION_EXPRESSION,manualConversationSelection:true,matchesPage:(url)=>url.pathname.replace(/\/+$/,"")===""&&(!url.hash||/^#\/whisper(?:\/mid\d+)?\/?(?:\?.*)?$/.test(url.hash)),messageEntryUrl:"https://message.bilibili.com/",trustedNavOrigin:"bilibili.com",isLoginRedirect:(url)=>url.hostname==="passport.bilibili.com",conversationListExpression:BILIBILI_LIST_INSPECTION_EXPRESSION,sendButtonElement:"B 站私信发送按钮",isInserted:(ready,text)=>normalizeComposerText(ready.composerText,{collapseHorizontalWhitespace:true})===normalizeComposerText(text,{collapseHorizontalWhitespace:true})&&!ready.sendButton.disabled};const TAOBAO_SITE={host:"market.m.taobao.com",expression:TAOBAO_INSPECTION_EXPRESSION,manualConversationSelection:true,matchesPage:(url)=>["/app/im/chat/index.html","/app/im/chat-core/index.html"].includes(url.pathname.replace(/\/+$/,"")),pageOptions:(url)=>url.pathname.replace(/\/+$/,"")==="/app/im/chat/index.html"?{expression:TAOBAO_IFRAME_INSPECTION_EXPRESSION,conversationListExpression:TAOBAO_IFRAME_LIST_INSPECTION_EXPRESSION,snapshotRefs:true}:{},messageEntryUrl:"https://market.m.taobao.com/app/im/chat-core/index.html",trustedNavOrigin:"taobao.com",isLoginRedirect:(url)=>url.hostname==="login.taobao.com"||url.hostname==="login.m.taobao.com",conversationListExpression:TAOBAO_LIST_INSPECTION_EXPRESSION,participantRoles:{self:"买家",opponent:"商家客服"},sendButtonElement:"淘宝客服发送按钮",typeOptions:{allowFailure:true},isInserted:(ready,text)=>ready.composerText===text};const ALIBABA_SITE={host:"air.1688.com",expression:ALIBABA_INSPECTION_EXPRESSION,manualConversationSelection:true,matchesPage:(url)=>["/app/ocms-fusion-components-1688/def_cbu_web_im/index.html","/app/ocms-fusion-components-1688/def_cbu_web_im_core/index.html"].includes(url.pathname.replace(/\/+$/,"")),pageOptions:(url)=>url.pathname.replace(/\/+$/,"")==="/app/ocms-fusion-components-1688/def_cbu_web_im/index.html"?{expression:ALIBABA_IFRAME_INSPECTION_EXPRESSION,conversationListExpression:ALIBABA_IFRAME_LIST_INSPECTION_EXPRESSION,snapshotRefs:true}:{},messageEntryUrl:"https://air.1688.com/app/ocms-fusion-components-1688/def_cbu_web_im_core/index.html",trustedNavOrigin:"1688.com",isLoginRedirect:(url)=>url.hostname==="login.1688.com",conversationListExpression:ALIBABA_LIST_INSPECTION_EXPRESSION,isTrustedDocumentHost:(host)=>host==="1688.com"||host.endsWith(".1688.com"),titleAsConversationKey:true,sendButtonElement:"1688 消息发送按钮",typeOptions:{allowFailure:true},isInserted:(ready,text)=>ready.composerText===text};const VIP_SITE={host:"400-pc.vip.com",expression:VIP_INSPECTION_EXPRESSION,participantRoles:{self:"消费者",opponent:"客服"},matchesPage:(url)=>url.pathname.replace(/\/+$/,"")==="/chat-h5/csm/vchat/index.html",messageEntryUrl:"https://400-pc.vip.com/chat-h5/csm/vchat/index.html",trustedNavOrigin:"vip.com",isTrustedDocumentHost:(host)=>host==="400.vip.com"||host==="400-pc.vip.com",sendKey:"Enter",isInserted:(ready,text)=>ready.composerText===text};const BOSS_SITE={host:"www.zhipin.com",expression:BOSS_INSPECTION_EXPRESSION,manualConversationSelection:true,participantRoles:{self:"求职者",opponent:"招聘者"},matchesPage:(url)=>url.pathname.replace(/\/+$/,"")==="/web/geek/chat",messageEntryUrl:"https://www.zhipin.com/web/geek/chat",trustedNavOrigin:"zhipin.com",isLoginRedirect:(url)=>url.hostname==="www.zhipin.com"&&url.pathname.startsWith("/web/user"),conversationListExpression:BOSS_LIST_INSPECTION_EXPRESSION,requireConversationKey:true,sendKey:"Enter",isInserted:(ready,text)=>normalizeComposerText(ready.composerText)===normalizeComposerText(text)&&ready.sendButton?.disabled!==true};const SITE_CONFIGS=new Map([["message.bilibili.com",BILIBILI_SITE],["market.m.taobao.com",TAOBAO_SITE],["air.1688.com",ALIBABA_SITE],["400.vip.com",VIP_SITE],["400-pc.vip.com",VIP_SITE],["www.zhipin.com",BOSS_SITE]]);function resolveSupportedMessagePage(candidate){let url;try{url=new URL(candidate)}catch{return null}if(url.protocol!=="https:"||url.port&&url.port!=="443")return null;const site=SITE_CONFIGS.get(normalizeHost(url.hostname));return site&&(!site.matchesPage||site.matchesPage(url))?{pageUrl:url.href,site,url}:null}export function normalizeSupportedMessagePage(candidate){return resolveSupportedMessagePage(candidate)?.pageUrl??""}export function matchesMessageReplyPage(targetUrl,currentUrl){const targetPage=resolveSupportedMessagePage(targetUrl);const currentPage=resolveSupportedMessagePage(currentUrl);if(!targetPage||!currentPage)return false;if(currentPage.site!==targetPage.site)return false;const normalizeSearch=(url)=>[...url.searchParams.entries()].sort(([leftKey,leftValue],[rightKey,rightValue])=>leftKey.localeCompare(rightKey)||leftValue.localeCompare(rightValue));const targetSearch=JSON.stringify(normalizeSearch(targetPage.url));const currentSearch=JSON.stringify(normalizeSearch(currentPage.url));return targetSearch===currentSearch&&(!targetPage.site.hashIdentifiesPage||targetPage.url.hash===currentPage.url.hash)}export function resolveNavigationOrigin(candidate){let url;try{url=new URL(candidate)}catch{return}if(url.protocol!=="https:")return;const host=normalizeHost(url.hostname);for(const site of SITE_CONFIGS.values()){if(!site.messageEntryUrl||!site.trustedNavOrigin)continue;if(host===site.trustedNavOrigin||host.endsWith("."+site.trustedNavOrigin))return{site}}return}export function normalizeConversationItems(items){if(!Array.isArray(items))return[];return items.map((item)=>{const x=item?.x==null?NaN:Number(item.x);const y=item?.y==null?NaN:Number(item.y);return{conversationKey:typeof item?.conversationKey==="string"?item.conversationKey.trim():"",title:typeof item?.title==="string"?item.title.trim():"",hasUnread:item?.hasUnread===true,click:[x,y].every((number)=>Number.isFinite(number)&&number>=0&&number<=1)?{x,y}:null}}).filter((item)=>item.title||item.conversationKey)}export function selectFirstUnreadItem(items){return items.find((item)=>item.hasUnread)||null}export function matchesLockedConversation(chat,target){if(!chat?.conversationKey||!chat?.chatTitle)return false;if(target.conversationKey&&chat.conversationKey){return(chat.selectionKey||chat.conversationKey)===target.conversationKey}if(!target.title)return false;if(chat.chatTitle===target.title)return true;const[firstSegment]=chat.chatTitle.split(" / ");return firstSegment===target.title}export function matchesContactTitle(title,contactName,{exact=false}={}){const normalize=(value)=>String(value??"").replace(/\s+/g,"").toLowerCase();const normalizedTitle=normalize(title);const normalizedContact=normalize(contactName);if(!normalizedTitle||!normalizedContact)return false;return exact?normalizedTitle===normalizedContact:normalizedTitle.includes(normalizedContact)}export function resolveSiteAdapter({pageUrl,useBrowser}){let url;try{url=new URL(pageUrl)}catch{fail("page_not_bound",ERROR_MESSAGES.page_not_bound)}if(url.protocol!=="https:"||url.port&&url.port!=="443"){fail("unsupported_site",ERROR_MESSAGES.unsupported_site)}const host=normalizeHost(url.hostname);for(const[domain,site]of SITE_CONFIGS){if(host===domain){if(site.matchesPage&&!site.matchesPage(url))fail("wrong_chat",ERROR_MESSAGES.wrong_chat);const pageSite=site.pageOptions?{...site,...site.pageOptions(url)}:site;return createDomAdapter({useBrowser,site:pageSite,domain})}}fail("unsupported_site",ERROR_MESSAGES.unsupported_site)}function createDomAdapter({useBrowser,site,domain}){const readChat=async(expectedConversationKey="",snapshotHint,expectedDocumentHost="")=>{const chat=await inspectChat({useBrowser,site,snapshotHint});assertChat(chat,expectedConversationKey,site,{expectedDocumentHost});return chat};const readConversationList=async()=>{if(!site.conversationListExpression){fail("conversation_list_unsupported",ERROR_MESSAGES.conversation_list_unsupported)}const refs=site.snapshotRefs?await snapshotCandidateRefs(useBrowser):[undefined];let inspected;for(const ref of refs){const output=await useBrowser("browser_evaluate",{expression:site.conversationListExpression,await_promise:false,use_main_world:false,...ref?{ref}:{}},{allowFailure:true});const candidate=browserActionFailed(output)?undefined:findStructuredValue(output?.evaluationResult||output,(value)=>Array.isArray(value?.items)&&typeof value?.host==="string");if(!candidate||!isTrustedListHost(candidate.host,site))continue;if(site.snapshotRefs&&!candidate.items.length)continue;inspected=candidate;break}if(!inspected){fail("conversation_list_unavailable",ERROR_MESSAGES.conversation_list_unavailable)}const items=normalizeConversationItems(inspected.items).map((item)=>{if(site.requireConversationKey&&(!item.conversationKey||inspected.items.filter((other)=>other.conversationKey===item.conversationKey).length!==1)){return{...item,click:null}}return site.snapshotRefs?{...item,click:item.conversationKey?{conversationKey:item.conversationKey}:null}:item});return{host:inspected.host,items}};return{domain,readChat,readConversationList,async clickConversation(item){if(!item?.click){fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}if(site.snapshotRefs){const ref=await resolveConversationRef(useBrowser,site,item);await interactWithTarget(()=>useBrowser("browser_click",{ref,element:`会话「${item.title}」`}));return}await interactWithTarget(()=>useBrowser("browser_click_coords",{scaled_x:item.click.x,scaled_y:item.click.y}))},async sendReply(text,expectedConversationKey,expectedDocumentHost){const fresh=await readChat(expectedConversationKey,undefined,expectedDocumentHost);const priorSelfCount=countSelfMessages(fresh.messages,text);if(!fresh.composer){fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}const composerRef=fresh.composer.ref||await resolveComposerRef(useBrowser,fresh.composer);const typeOutput=await interactWithTarget(()=>useBrowser("browser_type",{ref:composerRef,text,clear_before_input:true,submit_on_enter:false},site.typeOptions));await new Promise((resolve)=>setTimeout(resolve,200));const ready=await readChat(expectedConversationKey,typeOutput,expectedDocumentHost);if(!site.sendKey&&!ready.sendButton){fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}if(!site.isInserted(ready,text)){fail("reply_not_inserted",ERROR_MESSAGES.reply_not_inserted)}let sendOutput;if(site.sendKey){sendOutput=await useBrowser("browser_press_key",{key:site.sendKey})}else if(ready.sendButton.ref){sendOutput=await interactWithTarget(()=>useBrowser("browser_click",{ref:ready.sendButton.ref,element:site.sendButtonElement}))}else{sendOutput=await interactWithTarget(()=>useBrowser("browser_click_coords",{scaled_x:ready.sendButton.x,scaled_y:ready.sendButton.y}))}try{for(let attempt=0;attempt<3;attempt++){if(attempt>0)await new Promise((resolve)=>setTimeout(resolve,600));const after=await inspectChat({useBrowser,site,snapshotHint:sendOutput});assertChat(after,expectedConversationKey,site,{allowMissingIdentity:true,expectedDocumentHost});if(countSelfMessages(after.messages,text)>priorSelfCount)return{verified:true}}}catch(error){if(isCancellation(error)){throw Object.assign(new Error(error.message,{cause:error}),{name:error.name,code:error.code,sendActionCompleted:true})}return{verified:false,reason:typeof error?.code==="string"?error.code:"verification_failed"}}return{verified:false,reason:"sent_message_not_observed"}}}}function isTrustedListHost(host,site){return site.isTrustedDocumentHost?site.isTrustedDocumentHost(host):host===site.host}async function snapshotCandidateRefs(useBrowser){const snapshot=await useBrowser("browser_snapshot",{});return[...new Set(collectStrings(snapshot).flatMap((text)=>text.split(/\r?\n/)).map(readRef).filter(Boolean))]}async function resolveConversationRef(useBrowser,site,item){for(const ref of await snapshotCandidateRefs(useBrowser)){const output=await useBrowser("browser_evaluate",{ref,expression:`(() => {
        const row = el.closest('.conversation-item')
        return { host: el.ownerDocument.defaultView.location.hostname,
          conversationRefMatches: !!row && row.id === ${JSON.stringify(item.conversationKey)} }
      })()`,await_promise:false,use_main_world:false},{allowFailure:true});const match=browserActionFailed(output)?undefined:findStructuredValue(output,(value)=>typeof value.conversationRefMatches==="boolean"&&typeof value.host==="string");if(match?.conversationRefMatches&&isTrustedListHost(match.host,site))return ref}fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}async function interactWithTarget(action){try{return await action()}catch(error){const message=error instanceof Error?error.message:String(error);if(error?.code==="browser_action_failed"||/element is unreachable/i.test(message)){fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}throw error}}async function inspectChat({useBrowser,site,snapshotHint}){let refs=site.snapshotRefs?await inspectSnapshotRefs(useBrowser,snapshotHint):undefined;let output;for(let attempt=0;attempt<2;attempt++){if(attempt>0){await new Promise((resolve)=>setTimeout(resolve,200));if(site.snapshotRefs){refs=await inspectSnapshotRefs(useBrowser)}}output=await useBrowser("browser_evaluate",{expression:site.expression,await_promise:false,use_main_world:false,...refs?.sendButtonRef?{ref:refs.sendButtonRef}:{}},{allowFailure:true});if(!browserActionFailed(output))break}if(browserActionFailed(output)){fail("browser_action_failed",ERROR_MESSAGES.read_failed)}const inspected=findInspectionValue(output?.evaluationResult)||findInspectionValue(output)||{};const chatTitle=typeof inspected.chatTitle==="string"?inspected.chatTitle.trim():"";const inspectedConversationKey=typeof inspected.conversationKey==="string"?inspected.conversationKey.trim():"";return{host:typeof inspected.host==="string"?inspected.host.trim().toLowerCase():"",chatTitle,participantRoles:refs?.participantRoles||site.participantRoles,conversationKey:inspectedConversationKey||(site.titleAsConversationKey&&chatTitle?`title:${chatTitle}`:""),...typeof inspected.selectionKey==="string"?{selectionKey:inspected.selectionKey}:{},messages:Array.isArray(inspected.messages)?inspected.messages:[],composer:normalizeTarget(inspected.composer,refs?.composerRef),composerText:typeof inspected.composerText==="string"?inspected.composerText.trim():"",sendButton:normalizeSendButton(inspected.sendButton,refs?.sendButtonRef)}}async function resolveComposerRef(useBrowser,composer){const snapshot=await useBrowser("browser_snapshot",{});const candidates=[...new Set(collectStrings(snapshot).flatMap((text)=>text.split(/\r?\n/)).filter((line)=>/(?:textbox|application)/i.test(line)).map(readRef).filter(Boolean))];for(const ref of candidates){const output=await useBrowser("browser_evaluate",{ref,expression:`(() => {
        const doc = el.ownerDocument
        const view = doc.defaultView
        const target = doc.elementFromPoint(${composer.x} * view.innerWidth, ${composer.y} * view.innerHeight)
        return { composerRefMatches: !!target && (el === target || el.contains(target))
          && (el.matches('textarea,input') || el.isContentEditable) }
      })()`,await_promise:false,use_main_world:false});const result=findStructuredValue(output,(value)=>typeof value.composerRefMatches==="boolean");if(!browserActionFailed(output)&&result?.composerRefMatches)return ref}fail("target_not_interactable",ERROR_MESSAGES.target_not_interactable)}async function inspectSnapshotRefs(useBrowser,snapshotHint){const hintedRefs=findSnapshotRefs(snapshotHint);if(hintedRefs)return hintedRefs;const output=await useBrowser("browser_snapshot",{});const refs=findSnapshotRefs(output);if(refs)return refs;fail("conversation_not_ready",ERROR_MESSAGES.conversation_not_ready)}function findSnapshotRefs(output){const texts=collectStrings(output).filter((text)=>text.includes("[ref=e")).sort((left,right)=>countRefs(right)-countRefs(left));const participantRoles=infer1688ParticipantRoles(texts.join(`
`));for(const text of texts){const lines=text.split(/\r?\n/);for(let index=0;index<lines.length;index++){const sendButtonRef=exactSendButtonRef(lines[index]);if(!sendButtonRef)continue;for(let candidateIndex=index-1;candidateIndex>=Math.max(0,index-80);candidateIndex--){const line=lines[candidateIndex];if(!/(?:textbox|application)/i.test(line)||/(?:搜索|search|联系人)/i.test(line))continue;const composerRef=readRef(line);if(composerRef)return{composerRef,sendButtonRef,participantRoles}}}}return}function infer1688ParticipantRoles(text){const buyerScore=(/buyer_order_list\.htm/i.test(text)?4:0)+(/(?:采购车|当前的采购需求|采购数量|询盘)/u.test(text)?2:0);const sellerScore=(/seller_order_list\.htm/i.test(text)?4:0)+(/(?:卖家工作台|已卖出的货品|生意参谋|待发货订单)/u.test(text)?2:0);if(buyerScore===sellerScore)return;return buyerScore>sellerScore?{self:"买家",opponent:"卖家"}:{self:"卖家",opponent:"买家"}}function assertChat(chat,expectedConversationKey,site,{allowMissingIdentity=false,expectedDocumentHost=""}={}){const trustedDocumentHost=site.isTrustedDocumentHost?site.isTrustedDocumentHost(chat.host):chat.host===site.host;if(!trustedDocumentHost){fail("wrong_site",ERROR_MESSAGES.wrong_site)}if(expectedDocumentHost&&chat.host!==expectedDocumentHost){fail("document_changed",ERROR_MESSAGES.document_changed)}if(!allowMissingIdentity&&(!chat.conversationKey||!chat.chatTitle)){fail(site.manualConversationSelection?"conversation_selection_required":"wrong_chat",ERROR_MESSAGES.wrong_chat)}if(expectedConversationKey&&chat.chatTitle&&chat.conversationKey&&chat.conversationKey!==expectedConversationKey){fail("chat_changed",ERROR_MESSAGES.chat_changed)}if(chat.messages.some((message)=>!["self","opponent"].includes(message?.role))){fail("role_ambiguous",ERROR_MESSAGES.role_ambiguous)}}function countSelfMessages(messages,text){const target=normalizeMessageText(text);return messages.filter((message)=>message?.role==="self"&&normalizeMessageText(message?.text)===target).length}function findInspectionValue(value,depth=0){return findStructuredValue(value,(candidate)=>typeof candidate.host==="string"&&Array.isArray(candidate.messages),depth)}function findStructuredValue(value,predicate,depth=0){if(depth>8||value==null)return;if(typeof value==="string"){const embeddedResult=extractEmbeddedEvaluationResult(value);if(embeddedResult!==undefined){const found=findStructuredValue(embeddedResult,predicate,depth+1);if(found)return found}try{return findStructuredValue(JSON.parse(value),predicate,depth+1)}catch{return}}if(Array.isArray(value)){for(const item of value){const found=findStructuredValue(item,predicate,depth+1);if(found)return found}return}if(typeof value!=="object")return;if(predicate(value))return value;for(const nested of Object.values(value)){const found=findStructuredValue(nested,predicate,depth+1);if(found)return found}return}function extractEmbeddedEvaluationResult(text){const match=/"evaluation_result"\s*:/.exec(text);if(!match)return;const start=text.indexOf("{",match.index+match[0].length);if(start<0)return;let depth=0;let inString=false;let escaped=false;for(let cursor=start;cursor<text.length;cursor+=1){const char=text[cursor];if(inString){if(escaped)escaped=false;else if(char==="\\")escaped=true;else if(char==='"')inString=false;continue}if(char==='"')inString=true;else if(char==="{")depth+=1;else if(char==="}"&&--depth===0){try{return JSON.parse(text.slice(start,cursor+1))}catch{return}}}return}function normalizeHost(host){return String(host||"").trim().toLowerCase()}function normalizeTarget(value,ref){if(ref)return{ref};if(!value||typeof value!=="object")return null;const x=Number(value.x);const y=Number(value.y);if(![x,y].every((number)=>Number.isFinite(number)&&number>=0&&number<=1))return null;return{x,y}}function normalizeSendButton(value,ref){const target=normalizeTarget(value,ref);if(!target)return null;return{...target,disabled:value?.disabled===true}}function collectStrings(value,depth=0,selected=[]){if(depth>8||value==null)return selected;if(typeof value==="string"){selected.push(value);return selected}if(Array.isArray(value)){for(const item of value)collectStrings(item,depth+1,selected);return selected}if(typeof value==="object"){for(const nested of Object.values(value))collectStrings(nested,depth+1,selected)}return selected}function exactSendButtonRef(line){return/\bbutton\s+"发送"(?:\s|\[|:)/i.test(line)?readRef(line):""}function readRef(line){return String(line||"").match(/\[ref=(e\d+)\]/)?.[1]||""}function countRefs(text){return text.match(/\[ref=e\d+\]/g)?.length||0}