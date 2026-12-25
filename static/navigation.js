(() => {
  const button = document.getElementById("locate-start");
  const panel = document.querySelector(".nav-panel");
  if (!button || !panel || !navigator.geolocation) return;

  const status = document.getElementById("location-status");
  const errorBox = document.getElementById("nav-error");
  const options = document.getElementById("nav-options");
  const destination = {
    lon: Number(panel.dataset.lon),
    lat: Number(panel.dataset.lat),
    name: panel.dataset.name,
    city: panel.dataset.city,
  };

  function outOfChina(lon, lat) {
    return lon < 72.004 || lon > 137.8347 || lat < 0.8293 || lat > 55.8271;
  }

  // Convert browser GPS (WGS-84) to AMap's GCJ-02 coordinate system.
  function gpsToGcj02(lon, lat) {
    if (outOfChina(lon, lat)) return [lon, lat];
    const pi = Math.PI;
    const a = 6378245.0;
    const ee = 0.00669342162296594323;
    let dLat = -100 + 2 * lon + 3 * lat + 0.2 * lat * lat + 0.1 * lon * lat + 0.2 * Math.sqrt(Math.abs(lon));
    dLat += (20 * Math.sin(6 * lon * pi) + 20 * Math.sin(2 * lon * pi)) * 2 / 3;
    dLat += (20 * Math.sin(lat * pi) + 40 * Math.sin(lat / 3 * pi)) * 2 / 3;
    dLat += (160 * Math.sin(lat / 12 * pi) + 320 * Math.sin(lat * pi / 30)) * 2 / 3;
    let dLon = 300 + lon + 2 * lat + 0.1 * lon * lon + 0.1 * lon * lat + 0.1 * Math.sqrt(Math.abs(lon));
    dLon += (20 * Math.sin(6 * lon * pi) + 20 * Math.sin(2 * lon * pi)) * 2 / 3;
    dLon += (20 * Math.sin(lon * pi) + 40 * Math.sin(lon / 3 * pi)) * 2 / 3;
    dLon += (150 * Math.sin(lon / 12 * pi) + 300 * Math.sin(lon / 30 * pi)) * 2 / 3;
    const radLat = lat / 180 * pi;
    let magic = Math.sin(radLat);
    magic = 1 - ee * magic * magic;
    const sqrtMagic = Math.sqrt(magic);
    dLat = dLat * 180 / ((a * (1 - ee)) / (magic * sqrtMagic) * pi);
    dLon = dLon * 180 / (a / sqrtMagic * Math.cos(radLat) * pi);
    return [lon + dLon, lat + dLat];
  }

  function showRoutes(lon, lat) {
    const point = gpsToGcj02(lon, lat);
    const start = point[0].toFixed(6) + "," + point[1].toFixed(6) + ",我的位置";
    const end = destination.lon.toFixed(6) + "," + destination.lat.toFixed(6) + "," + destination.name;
    const modes = [["walk", "步行"], ["car", "驾车"], ["bus", "公共交通"]];
    options.replaceChildren();
    for (const [mode, label] of modes) {
      const url = new URL("https://uri.amap.com/navigation");
      url.search = new URLSearchParams({
        from: start,
        to: end,
        mode,
        src: "qingxingcheng",
        callnative: "1",
      }).toString();
      const link = document.createElement("a");
      link.className = "button button-primary";
      link.href = url.toString();
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = label + "路线 →";
      options.append(link);
    }
    status.textContent = "已获取当前位置。选择出行方式后，高德地图将显示路线与预计耗时。";
    options.hidden = false;
    errorBox.textContent = "";
    button.textContent = "重新获取位置";
  }

  button.addEventListener("click", () => {
    button.disabled = true;
    status.textContent = "正在请求浏览器定位权限…";
    errorBox.textContent = "";
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        button.disabled = false;
        showRoutes(coords.longitude, coords.latitude);
      },
      (err) => {
        button.disabled = false;
        status.textContent = "尚未取得当前位置。";
        errorBox.textContent = err.code === 1
          ? "定位权限被拒绝。请在浏览器地址栏左侧的站点权限中允许“位置信息”，然后重试。"
          : "定位失败或超时。请检查设备定位与网络后重试。";
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 },
    );
  });
})();
