// The title is presentation metadata. The asset key, the linked file name
// and its fingerprint remain untouched so a disconnected file can be found.
function renameNode(n,anchor){
  if(!n||current(n.id)!==n)return;
  const node=nodes.get(n.id),row=layerRows.get(n.id);
  const title=layerTitle(n);
  const labels=[...(node?.querySelectorAll('.card-title,.shape-name,.note-name,.air-canvas-name,.arrow-label')||[])];
  if(row?.name)labels.push(row.name);
  const visible=e=>e?.isConnected&&e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
  if(!visible(anchor))anchor=labels.find(visible);
  if(!anchor&&node&&visible(node))anchor=node;
  if(!anchor)return;
  const previous=labels.map(e=>e instanceof HTMLInputElement?e.value:e.textContent);
  const paint=(value,reset=false)=>{
    labels.forEach((e,i)=>{
      const text=reset?previous[i]:value;
      if(e instanceof HTMLInputElement)e.value=text;
      else e.textContent=text;
    });
  };
  inlineName(anchor,title,next=>{
    if(current(n.id)!==n)return;
    checkpoint();
    if(n.type==='arrow'){
      n.layerName=next;
      if(n.label)n.label=next;
      drawArrow(n,node);
    }else{
      n.title=next;
      delete n.layerName;
    }
    paint(next);
    refreshLayerNames();
    if(selection.has(n.id))renderInspector();
    scheduleMap(true);
    persist();
  },text=>paint(text,text===title));
}
function renameLayer(n){
  renameNode(n,layerRows.get(n.id)?.name);
}
function renameGroup(id){
  const page=board,group=layerTree().groups.get(id),label=groupRows.get(id)?.name;
  if(!group||!label)return;
  inlineName(label,group.group.name,name=>{
    if(board!==page||!layerTree().groups.has(id))return;
    checkpoint();updateGroupEntry(id,{name});renderLayers();persist();
  },text=>{label.textContent=text;});
}
function canvasTitles(n,node){
  if(['sticky','ink','shape'].includes(n.type)){
    const label=el('span','air-canvas-name');
    label.textContent=layerTitle(n);
    label.title='Двойной щелчок — переименовать';
    label.ondblclick=ev=>{ev.stopPropagation();renameNode(n,label);};
    node.append(label);
  }
  const label=node.querySelector('.card-title');
  if(label)label.title='Двойной щелчок — переименовать';
  if(n.type==='shape'){
    node.addEventListener('dblclick',e=>{
      if(!e.target.closest('button,.shape-handles,.air-canvas-name,[data-port]'))renameNode(n,node.querySelector('.shape-name'));
    });
  }
}
