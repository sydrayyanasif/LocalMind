'use strict'
const $=id=>document.getElementById(id)
function el(tag,text='',cls=''){
  const node=document.createElement(tag)
  node.className=cls
  node.textContent=text
  return node
}
const icons={
  plus:'M5 12h14M12 5v14',upload:'M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6',
  save:'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',
  arrow:'M12 20V4M5 11l7-7 7 7',panel:'M3 4h18v16H3zM9 4v16',
  disk:'M4 3h13l4 4v14H4zM8 21v-8h9v8M8 3v5h7V3',
  moon:'M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z',
  lines:'M3 5h18M3 12h14M3 19h9',split:'M2 5h8v14H2zM14 5h8v14h-8z',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6'
}
for(const icon of document.querySelectorAll('[data-icon]')){
  const path=icons[icon.dataset.icon]
  icon.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+path+'"/></svg>'
}
let docs=[],selected=new Set(),busy=false,chat=null,turns=[]
const headers={'X-Session':'SESSION_KEY'}
const mobile=()=>matchMedia('(max-width:760px)').matches
const statusText=s=>$('status').textContent=s
const searchHint='Find evidence searches locally. Choose Ask for an AI answer or Summarize for an overview.'
let provider={provider:'local'}, settingsVersion=0
function modelChanged(){
  const local=$('model').value==='local'
  $('cloudSettings').hidden=local
  $('consent').required=!local
  $('applyProvider').textContent=local?'Use local':'Verify and use Groq'
  $('providerError').textContent=''
}
$('model').onchange=modelChanged
$('provider').onclick=()=>{
  settingsVersion++
  $('model').value=provider.model||'local'
  $('consent').checked=false
  $('fallback').checked=provider.fallback??true
  $('groqKey').placeholder=provider.apiKey?'Leave blank to reuse this tab’s key':'Paste key or use GROQ_API_KEY'
  modelChanged()
  $('settings').showModal()
}
$('cancelSettings').onclick=()=>$('settings').close()
$('settings').onclose=()=>{$('groqKey').value=''}
$('providerForm').onsubmit=async e=>{
  e.preventDefault()
  const model=$('model').value
  if(model==='local'){
    provider={provider:'local'}
    $('provider').textContent='Local ▾'
    statusText('Local processing · Ollama')
  }else{
    const apiKey=$('groqKey').value.trim()||provider.apiKey||''
    const next={provider:'groq',model,apiKey,consent:$('consent').checked,fallback:$('fallback').checked}
    const version=settingsVersion
    const controls=$('settings').querySelectorAll('input,select,#applyProvider')
    controls.forEach(control=>control.disabled=true)
    $('providerError').textContent='Checking model access…'
    try{
      await api('groq-check',{model,apiKey})
      if(!$('settings').open||settingsVersion!==version)return
    }catch(err){
      $('providerError').textContent=err.message
      return
    }finally{
      controls.forEach(control=>control.disabled=false)
    }
    provider=next
    if($('mode').value==='mind')preset('ask')
    $('provider').textContent=model.endsWith('-20b')?'Groq 20B ▾':'Groq 120B ▾'
    statusText('Groq connected · Retrieved excerpts will be sent to Groq.')
  }
  $('settings').close()
}
function showSide(){
  document.body.classList.remove('collapsed')
  if(mobile())$('side').classList.add('open')
}
$('toggle').onclick=()=>mobile()?$('side').classList.toggle('open'):document.body.classList.toggle('collapsed')
$('closeSide').onclick=()=>$('side').classList.remove('open')
document.addEventListener('keydown',e=>{if(e.key==='Escape')$('side').classList.remove('open')})
$('theme').onclick=()=>document.body.classList.toggle('dark')
async function refreshSystem(){
  $('systemDetails').textContent='Checking local services…'
  try{
    const s=await api('system-status')
    $('systemDetails').textContent=[
      'Ollama: '+(s.ollama?'Connected':'Not responding'),
      'Answer model '+s.answer_model+': '+(s.answer_ready?'Available':'Not found'),
      'Embedding model: '+(s.embeddings_ready?'Available':'Not found'),
      'Vector index: '+(s.vector_ready?'Ready ('+s.vector_indexed+' indexed sources)':'Unavailable; local fallback active'),
      'Scanned PDF OCR: '+(s.ocr_ready?'Engine found':'Tesseract not found')
    ].join('\n')
  }catch(e){$('systemDetails').textContent='Could not check local services. '+e.message}
}
$('systemOpen').onclick=()=>{$('systemPanel').showModal();refreshSystem()}
$('systemClose').onclick=()=>$('systemPanel').close()
$('systemRefresh').onclick=refreshSystem
async function api(path,data={},file=null){
  const r=await fetch('/'+path,{method:'POST',headers:{...headers,'X-Name':file?encodeURIComponent(file.name):''},body:file||JSON.stringify(data)})
  const v=await r.json()
  if(!r.ok)throw Error(v.error||'Request failed')
  return v
}
function wait(value,s){
  busy=value
  statusText(s)
  for(const b of document.querySelectorAll('button,input,select')){
    if(!['toggle','theme','closeSide'].includes(b.id))b.disabled=value
  }
}
function render(){
  modeInfo()
  $('count').textContent='Sources · '+docs.length
  $('files').replaceChildren()
  $('all').textContent=selected.size===docs.length&&docs.length?'Clear':'Select all'

  $('primary').hidden=$('formats').hidden=!!docs.length
  if(!docs.length)$('files').append(el('small','No documents yet'))
  for(const d of docs){
    const l=el('label'),c=el('input'),s=el('span',d.name),x=el('button','×')
    c.type='checkbox'
    c.checked=selected.has(d.name)
    c.onchange=()=>{c.checked?selected.add(d.name):selected.delete(d.name);render()}
    s.append(el('small',d.count+(d.count===1?' passage':' passages')+' · '+(d.hybrid?'Hybrid':'Keyword')))
    x.title='Remove '+d.name
    x.onclick=async e=>{
      e.preventDefault()
      if(!confirm('Remove '+d.name+' from the local index? Excerpts in saved chats remain until you delete those chats.'))return
      wait(true,'Removing…')
      try{
        docs=await api('remove',{name:d.name})
        selected.delete(d.name)
        render()
        wait(false,'Source removed. Saved chats keep their excerpts.')
      }catch(err){wait(false,err.message)}
    }
    l.append(c,s,x)
    $('files').append(l)
  }
}
async function add(files){
  if(busy||!files.length)return
  $('notice').textContent=''
  showSide()
  for(const [i,f] of files.entries()){
    const msg='Indexing '+(i+1)+' of '+files.length+' · '+f.name
    $('uploadState').textContent=msg
    wait(true,msg)
    try{
      if(!/\.(pdf|docx?|pptx?|xlsx?)$/i.test(f.name)||f.size>104857600)throw Error('Unsupported file or over 100 MB')
      docs=await api('upload',{},f)
      selected.add(f.name)
      render()
    }catch(e){$('notice').textContent+=f.name+' — '+e.message+'\n'}
  }
  $('uploadState').textContent=''
  wait(false,'Extracted text and search index saved on this device.')
  if(!$('notice').textContent)$('side').classList.remove('open')
}
$('primary').onclick=$('drop').onclick=()=>$('pick').click()
$('pick').onchange=e=>{add([...e.target.files]);e.target.value=''}
document.ondragover=e=>{e.preventDefault();$('drop').classList.add('over')}
document.ondrop=e=>{e.preventDefault();$('drop').classList.remove('over');add([...e.dataTransfer.files])}
document.ondragleave=()=>$('drop').classList.remove('over')
$('all').onclick=()=>{selected=new Set(selected.size===docs.length?[]:docs.map(d=>d.name));render()}

const starters={summary:'What are the main points?',compare:'What are the key differences and similarities?'}
function modeInfo(){
  const mind=$('mode').value==='mind'
  $('scope').textContent=selected.size?selected.size+' selected':mind?'No files':'0 selected'
  $('ideas').hidden=!mind
  $('intro').textContent=mind?'Chat privately, plan a project or bring in your documents.':'Choose sources to find evidence, compare files or get a summary.'
  $('q').placeholder=mind?'Ask anything, or follow up on our conversation...':$('mode').value==='search'?'Search for words or topics...':'Ask about your sources...'
  $('provider').textContent=mind||!provider.model?'Local \u25be':provider.model.endsWith('-20b')?'Groq 20B \u25be':'Groq 120B \u25be'
}
function preset(m){
  $('mode').value=m
  modeInfo()
  statusText(m==='mind'?'Local only. Memory can be managed in the sidebar.':m==='search'?searchHint:'Answer model: '+(provider.model||'Local Ollama'))
  if(!$('q').value.trim()||Object.values(starters).includes($('q').value))$('q').value=starters[m]||''
  $('q').focus()
}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>preset(b.dataset.mode))
$('mode').onchange=e=>preset(e.target.value)

function highlighted(text,q,answer){
  const p=el('p')
  const skip=new Set('this that with from they have were what their will then where does when about which how the and can are for'.split(' '))
  const words=s=>s.toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]
  const tokens=new Set([...words(q),...words(answer.replace(/\[\d+\]/g,''))].filter(w=>!skip.has(w)&&(w.length>=3||/\d/.test(w))))
  for(const part of text.split(/([\p{L}\p{N}]+)/gu)){
    p.append(tokens.has(part.toLowerCase())?el('mark',part):part)
  }
  return p
}
function turn(v){
  const {q,mode,hits,answer}=v
  $('welcome').hidden=true
  const box=el('article','','turn'),a=el('p','','answer')
  box.append(el('p',q,'question'),el('b','LocalMind'),a)
  if(mode==='search'){
    const retry=el('button','Ask about this instead')
    retry.onclick=()=>{
      if(busy)return
      preset('ask')
      if(!$('q').value.trim())$('q').value=q
      statusText('Review your selected sources and question, then press Send.')
    }
    box.append(retry)
  }
  if(v.names?.length)box.append(el('small','Selected for this reply: '+v.names.join(', ')))
  if(v.model)box.append(el('small',(v.provider==='groq'?'Groq':'Ollama')+' · '+v.model+
    (v.usage?.total_tokens?' · '+v.usage.total_tokens+' tokens':'')))
  if(v.note_count)box.append(el('small','Local memory enabled · '+v.note_count+' notes in context'))
  if(v.warning)box.append(el('small',v.warning))
  if(v.citation_note)box.append(el('small',v.citation_note))
  if(mode==='summary')box.append(el('small','Summary based on '+hits.length+' sampled passages.'))
  const details=hits.map(([label,text],i)=>{
    const d=el('details')
    d.open=mode==='search'
    d.append(el('summary','['+(i+1)+'] '+label))
    const excerpt=v.evidence_excerpts?.[String(i+1)]
    if(excerpt && excerpt!==text && text.includes(excerpt)){
      d.append(el('small','Matching excerpt'),highlighted(excerpt,q,answer),el('small','Full passage'))
    }
    d.append(highlighted(text,q,answer))
    return d
  })
  for(const part of answer.split(/(\[\d+\])/)){
    const d=details[Number(part.slice(1,-1))-1]
    if(/^\[\d+\]$/.test(part)&&d&&(!v.evidence_ids||v.evidence_ids.includes(Number(part.slice(1,-1))))){
      const b=el('button',part,'cite')
      b.title='Show source passage'
      b.onclick=()=>{
        details.forEach(x=>x.classList.remove('focused'))
        d.open=true
        d.classList.add('focused')
        d.scrollIntoView({block:'nearest'})
      }
      a.append(b)
    }else a.append(part)
  }
  if(details.length)box.append(el('small','Source passages · Highlights show matching words'))
  if(mode==='compare'&&details.length){
    const pair=el('div','','pair'),cols=new Map()
    hits.forEach(([label],i)=>{
      const name=label.split(' / ')[0]
      if(!cols.has(name)){
        const col=el('section')
        col.append(el('b',name))
        cols.set(name,col)
        pair.append(col)
        details[i].open=true
      }
      cols.get(name).append(details[i])
    })
    box.append(pair)
  }else{
    if(details.length&&!a.querySelector('.cite'))details[0].open=true
    box.append(...details)
  }
  if(mode==='mind'){
    const pin=el('button','Save a memory')
    pin.onclick=()=>openMemory(q)
    box.append(pin)
  }
  $('thread').append(box)
  return box
}
function reset(){
  document.querySelectorAll('.turn').forEach(t=>t.remove())
  $('welcome').hidden=false
  turns=[]
  chat=null
  $('q').value=''
  $('mode').value='mind'
  $('q').placeholder='Ask a question about your sources…'
  modeInfo()
  $('side').classList.remove('open')
  document.querySelectorAll('.recent').forEach(x=>x.classList.remove('active'))
  statusText('New chat · Your previous conversations are saved locally.')
}
$('clear').onclick=reset
async function chats(){
  const list=await api('chats')
  $('chats').replaceChildren()
  if(!list.length)$('chats').append(el('small','Your conversations will appear here.'))
  for(const item of list){
    const row=el('div','','recent'+(chat===item.id?' active':''))
    const open=el('button',item.title),forget=el('button','×')
    open.title=item.title+' · '+new Date(item.updated*1000).toLocaleString()
    open.onclick=async()=>{
      wait(true,'Opening chat…')
      try{
        const data=await api('history',{chat:item.id})
        if(!data.length)throw Error('This chat was removed.')
        reset()
        chat=item.id
        row.classList.add('active')
        turns=data
        $('mode').value=data.at(-1).mode
        selected=new Set(data.at(-1).names.filter(n=>docs.some(d=>d.name===n)))
        render()
        let last
        for(const v of data)last=turn(v)
        last.scrollIntoView({block:'start'})
        wait(false,'Restored saved chat. Select available sources to continue.')
      }catch(e){wait(false,e.message)}
    }
    forget.title='Delete chat'
    forget.onclick=async()=>{
      if(!confirm('Delete this saved conversation and its excerpts?'))return
      wait(true,'Deleting…')
      try{
        await api('forget',{chat:item.id})
        if(chat===item.id)reset()
        await chats()
        wait(false,'Conversation deleted.')
      }catch(e){wait(false,e.message)}
    }
    row.append(open,forget)
    $('chats').append(row)
  }
}
async function ask(){
  const q=$('q').value.trim(),mode=$('mode').value
  if(busy)return
  const remember=mode==='mind' && q.match(/^(?:please\s+)?remember(?:\s+that|\s*:)?\s+(.+)$/is)
  if(remember && !q.endsWith('?')){
    openMemory(remember[1])
    $('noteStatus').textContent='Review before saving.'
    return
  }
  if(mode!=='mind'&&!selected.size){showSide();statusText('Add or select sources first.');if(!docs.length)$('pick').click();return}
  if(!q){$('q').focus();return}
  if(q.length>1500){statusText('Shorten your question to 1,500 characters or fewer.');return}
  wait(true,'Finding relevant passages…')
  const pending=el('article','','pending'),live=el('p','Searching…','answer')
  pending.append(el('p',q,'question'),el('b','LocalMind'),live)
  $('welcome').hidden=true
  $('thread').append(pending)
  pending.scrollIntoView({block:'start'})
  try{
    const options=mode==='mind'?{memory:$('useNotes').checked}:mode==='search'?{}:provider
    const r=await fetch('/ask',{method:'POST',headers,body:JSON.stringify({q,mode,names:[...selected],chat,...options})})
    if(!r.ok)throw Error('Refresh LocalMind and try again.')
    const reader=r.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer='',complete=false
    while(true){
      const {done,value}=await reader.read()
      if(done)break
      const lines=(buffer+value).split('\n')
      buffer=lines.pop()
      for(const line of lines){
        const msg=JSON.parse(line)
        if(msg.error)throw Error(msg.error)
        if(msg.reset){live.textContent='';statusText(msg.reset)}
        if(msg.assistant){live.textContent='';statusText('Thinking locally with Ollama...')}
        else if(msg.hits){live.textContent='';statusText('Generating from '+msg.hits.length+' passages…')}
        if(msg.token){
          const feed=$('thread'),near=feed.scrollHeight-feed.scrollTop-feed.clientHeight<75
          live.append(msg.token)
          if(near)feed.scrollTop=feed.scrollHeight
        }
        if(msg.done){
          complete=true
          chat=msg.chat
          pending.remove()
          turns.push(msg.done)
          turn(msg.done).scrollIntoView({block:'start'})
          if($('q').value.trim()===q)$('q').value=''
        }
      }
    }
    if(!complete)throw Error('Interrupted response. Please try again.')
    await chats()
    wait(false,mode==='search'?searchHint:'Saved locally · Verify important claims against the sources.')
  }catch(e){
    pending.remove()
    $('welcome').hidden=!!turns.length
    wait(false,e.message)
  }
}
$('send').onclick=ask
$('q').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask()}}
$('save').onclick=()=>{
  if(!turns.length){statusText('Ask a question before exporting.');return}
  const history=turns.map(v=>[v.q,v.answer,...v.hits.map(([n,b],i)=>'['+(i+1)+'] '+n+'\n'+b)].join('\n\n'))
  const a=el('a')
  a.download='LocalMind.txt'
  a.href=URL.createObjectURL(new Blob([history.join('\n\n———\n\n')],{type:'text/plain'}))
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),60000)
}
async function init(){
  wait(true,'Opening your local library…')
  try{
    docs=await api('library')
    selected=new Set(docs.map(d=>d.name))
    render()
    await chats()
    await loadNotes()
    wait(false,'Local processing · Check answers against the cited passages.')
  }catch(e){wait(false,'Connection lost. Restart LocalMind.')}
}
let editId=null
function editNote(body='',id=null){
  editId=id
  $('noteBody').value=body.slice(0,500)
  $('storeNote').textContent=id?'Update':'Save'
  $('cancelEdit').hidden=id===null
  $('noteStatus').textContent=body.length>500?'Review the first 500 characters.':''
}
async function loadNotes(){
  const notes=await api('notes')
  $('noteCount').textContent=notes.length
  $('notes').replaceChildren()
  for(const note of notes){
    const item=el('article'),edit=el('button','Edit'),remove=el('button','Forget')
    edit.onclick=()=>{editNote(note.body,note.id);$('noteBody').focus()}
    remove.onclick=async()=>{
      if(!confirm('Forget this memory? Saved chats will remain.'))return
      try{
        await api('note-delete',{id:note.id})
        if(editId===note.id)editNote()
        await loadNotes()
      }catch(err){$('noteStatus').textContent=err.message}
    }
    item.append(el('p',note.body),edit,remove)
    $('notes').append(item)
  }
}
function openMemory(body=''){
  editNote(body)
  $('memoryPanel').showModal()
  $('noteBody').focus()
  loadNotes().catch(e=>$('noteStatus').textContent=e.message)
}
$('memoryOpen').onclick=()=>openMemory()
$('closeMem').onclick=()=>$('memoryPanel').close()
$('cancelEdit').onclick=()=>editNote()
$('storeNote').onclick=async()=>{
  $('storeNote').disabled=true
  try{
    await api('note-save',{body:$('noteBody').value,id:editId})
    if(/^(\s*please\s+)?\s*remember\b/i.test($('q').value))$('q').value=''
    editNote()
    await loadNotes()
    $('noteStatus').textContent='Saved locally'
  }catch(err){$('noteStatus').textContent=err.message}
  finally{$('storeNote').disabled=false}
}
document.querySelectorAll('[data-idea]').forEach(b=>b.onclick=()=>{
  if(!$('q').value.trim())$('q').value=b.dataset.idea
  $('q').focus()
})
init()
