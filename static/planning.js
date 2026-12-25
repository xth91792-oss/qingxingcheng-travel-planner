(() => {
  const form = document.getElementById("route-plan-form");
  const locate = document.getElementById("locate-plan-start");
  const status = document.getElementById("plan-location-status");
  if (!form || !locate) return;

  function gpsToGcj02(lon, lat) {
    if (lon < 72.004 || lon > 137.8347 || lat < 0.8293 || lat > 55.8271) return [lon, lat];
    const pi=Math.PI, a=6378245, ee=0.006693421622965943;
    let dLat=-100+2*lon+3*lat+0.2*lat*lat+0.1*lon*lat+0.2*Math.sqrt(Math.abs(lon));
    dLat+=(20*Math.sin(6*lon*pi)+20*Math.sin(2*lon*pi))*2/3;
    dLat+=(20*Math.sin(lat*pi)+40*Math.sin(lat/3*pi))*2/3;
    dLat+=(160*Math.sin(lat/12*pi)+320*Math.sin(lat*pi/30))*2/3;
    let dLon=300+lon+2*lat+0.1*lon*lon+0.1*lon*lat+0.1*Math.sqrt(Math.abs(lon));
    dLon+=(20*Math.sin(6*lon*pi)+20*Math.sin(2*lon*pi))*2/3;
    dLon+=(20*Math.sin(lon*pi)+40*Math.sin(lon/3*pi))*2/3;
    dLon+=(150*Math.sin(lon/12*pi)+300*Math.sin(lon/30*pi))*2/3;
    const rad=lat/180*pi; let magic=Math.sin(rad); magic=1-ee*magic*magic;
    const root=Math.sqrt(magic);
    dLat=dLat*180/((a*(1-ee))/(magic*root)*pi);
    dLon=dLon*180/(a/root*Math.cos(rad)*pi);
    return [lon+dLon,lat+dLat];
  }

  locate.addEventListener("click", () => {
    if (!navigator.geolocation) { status.textContent="此浏览器不支持定位，请改用手动起点或其他浏览器。"; return; }
    locate.disabled=true; status.textContent="正在请求定位权限…位置只在你授权后读取。";
    navigator.geolocation.getCurrentPosition(({coords}) => {
      const [lon,lat]=gpsToGcj02(coords.longitude,coords.latitude);
      form.querySelector("#origin-longitude").value=lon.toFixed(6);
      form.querySelector("#origin-latitude").value=lat.toFixed(6);
      const flag=document.createElement("input"); flag.type="hidden"; flag.name="apply_current"; flag.value="1"; form.append(flag);
      status.textContent="已获取位置，正在按当前位置和开始时间优化路线…"; form.requestSubmit();
    }, err => {
      locate.disabled=false;
      status.textContent=err.code===1 ? "定位权限被拒绝。请在地址栏站点权限中允许位置信息后重试。" : "定位失败或超时，请检查设备定位后重试。";
    }, {enableHighAccuracy:true,timeout:15000,maximumAge:30000});
  });
})();
