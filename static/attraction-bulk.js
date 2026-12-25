(() => {
  const form=document.getElementById('bulk-plan-form');
  if(!form)return;
  const picks=[...document.querySelectorAll('input[name="attraction_ids"]')];
  const count=document.getElementById('bulk-selected-count');
  const mode=document.getElementById('bulk-mode');
  const planSelect=document.getElementById('bulk-plan-id');
  const planPicker=document.getElementById('bulk-plan-picker');
  const newFields=document.getElementById('bulk-new-fields');
  const start=form.elements.start_time;
  const status=document.getElementById('bulk-plan-status');

  function chosen(){return picks.filter(x=>x.checked)}
  function update(){
    const selected=chosen();
    count.textContent=`已选 ${selected.length} 个`;
    const city=selected[0]?.dataset.city||'';
    for(const box of picks){box.disabled=!!city&&box.dataset.city!==city;if(box.disabled)box.checked=false;}
    const matching=[...planSelect.options].filter(o=>!city||o.dataset.city===city);
    for(const option of planSelect.options)option.hidden=!!city&&option.dataset.city!==city;
    if(!matching.some(o=>o.selected)&&matching.length)planSelect.value=matching[0].value;
    if(city&&matching.length===0&&mode.value==='existing')mode.value='new';
    const isNew=mode.value==='new';
    newFields.hidden=!isNew;
    for(const input of newFields.querySelectorAll('input')){input.disabled=!isNew;input.required=isNew;}
    planSelect.disabled=isNew||matching.length===0;
    planSelect.required=!isNew;
    planPicker.hidden=isNew;
    if(!isNew&&planSelect.selectedOptions[0])start.value=planSelect.selectedOptions[0].dataset.start||start.value;
  }
  mode.addEventListener('change',update);
  planSelect.addEventListener('change',()=>{if(planSelect.selectedOptions[0]?.dataset.start)start.value=planSelect.selectedOptions[0].dataset.start;});
  picks.forEach(x=>x.addEventListener('change',update));
  form.addEventListener('submit',event=>{
    const selected=chosen();
    if(!selected.length){event.preventDefault();status.textContent='请先勾选要加入行程的景点。';return;}
    if(new Set(selected.map(x=>x.dataset.city)).size!==1){event.preventDefault();status.textContent='一条行程只能安排同一城市，请分城市分别提交。';}
  });
  update();

  function gpsToGcj(lon,lat){
    if(lon<72.004||lon>137.8347||lat<0.8293||lat>55.8271)return[lon,lat];
    const pi=Math.PI,a=6378245,ee=0.006693421622965943;
    let dLat=-100+2*lon+3*lat+.2*lat*lat+.1*lon*lat+.2*Math.sqrt(Math.abs(lon));
    dLat+=(20*Math.sin(6*lon*pi)+20*Math.sin(2*lon*pi))*2/3;
    dLat+=(20*Math.sin(lat*pi)+40*Math.sin(lat/3*pi))*2/3;
    dLat+=(160*Math.sin(lat/12*pi)+320*Math.sin(lat*pi/30))*2/3;
    let dLon=300+lon+2*lat+.1*lon*lon+.1*lon*lat+.1*Math.sqrt(Math.abs(lon));
    dLon+=(20*Math.sin(6*lon*pi)+20*Math.sin(2*lon*pi))*2/3;
    dLon+=(20*Math.sin(lon*pi)+40*Math.sin(lon/3*pi))*2/3;
    dLon+=(150*Math.sin(lon/12*pi)+300*Math.sin(lon/30*pi))*2/3;
    const rad=lat/180*pi;let magic=Math.sin(rad);magic=1-ee*magic*magic;const root=Math.sqrt(magic);
    dLat=dLat*180/((a*(1-ee))/(magic*root)*pi);dLon=dLon*180/(a/root*Math.cos(rad)*pi);
    return[lon+dLon,lat+dLat];
  }
  document.getElementById('bulk-current-location').addEventListener('click',()=>{
    if(!chosen().length){status.textContent='请先勾选要加入行程的景点。';return;}
    if(!navigator.geolocation){status.textContent='当前浏览器不支持定位，请使用普通批量规划，再到行程详情设置起点。';return;}
    const button=document.getElementById('bulk-current-location');button.disabled=true;status.textContent='等待浏览器定位授权…';
    navigator.geolocation.getCurrentPosition(({coords})=>{
      const [lon,lat]=gpsToGcj(coords.longitude,coords.latitude);
      form.querySelector('#bulk-origin-longitude').value=lon.toFixed(6);
      form.querySelector('#bulk-origin-latitude').value=lat.toFixed(6);
      status.textContent='已取得位置，正在批量加入并规划…';form.requestSubmit();
    },err=>{button.disabled=false;status.textContent=err.code===1?'定位权限被拒绝，请在浏览器站点权限中允许位置后重试。':'定位失败或超时，请检查设备定位后重试。';},{enableHighAccuracy:true,timeout:15000,maximumAge:30000});
  });
})();
