"""轻行程：仅使用 Python 标准库的 SQLite + HTTP 旅游路线规划系统。"""
from __future__ import annotations

import html
import csv
import io
import math
import re
import os
import sqlite3
from contextlib import contextmanager
import zipfile
import xml.etree.ElementTree as ET
import uuid
from email.parser import BytesParser
from email.policy import default as email_policy
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("TRIP_DATABASE", BASE / "instance" / "trip_planner.db"))
STATIC = BASE / "static"
UPLOADS = STATIC / "uploads"

# Approximate GCJ-02 map points for the bundled attraction catalog. Add coordinates
# to a custom attraction through its edit form for accurate routing.
ATTRACTION_COORDS = {
    "黄鹤楼": (114.307600, 30.544500), "湖北省博物馆": (114.359500, 30.561600),
    "东湖绿道": (114.393000, 30.554000), "户部巷": (114.300400, 30.547400),
    "归元禅寺": (114.255400, 30.546100), "故宫博物院": (116.397000, 39.916300),
    "天坛公园": (116.410800, 39.881000), "颐和园": (116.275500, 39.999800),
    "八达岭长城": (115.973000, 40.356000), "外滩": (121.490300, 31.240200),
    "豫园": (121.492400, 31.227200), "上海博物馆（人民广场馆）": (121.475600, 31.230400),
    "上海迪士尼乐园": (121.667400, 31.143400),
}


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS attractions(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE CHECK(length(name) BETWEEN 1 AND 60),city TEXT NOT NULL CHECK(length(city) BETWEEN 1 AND 40),category TEXT NOT NULL DEFAULT '其他',ticket REAL NOT NULL DEFAULT 0 CHECK(ticket>=0),visit_hours REAL NOT NULL DEFAULT 2 CHECK(visit_hours>0 AND visit_hours<=24),description TEXT NOT NULL DEFAULT '',image_url TEXT NOT NULL DEFAULT '',longitude REAL,latitude REAL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 80),city TEXT NOT NULL,travel_date TEXT NOT NULL,budget REAL NOT NULL DEFAULT 0 CHECK(budget>=0),notes TEXT NOT NULL DEFAULT '',start_time TEXT NOT NULL DEFAULT '09:00',origin_longitude REAL,origin_latitude REAL,route_mode TEXT NOT NULL DEFAULT 'transit',extra_cost REAL NOT NULL DEFAULT 0,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS plan_items(plan_id INTEGER NOT NULL REFERENCES plans(id) ON DELETE CASCADE,attraction_id INTEGER NOT NULL REFERENCES attractions(id) ON DELETE RESTRICT,sort_order INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(plan_id,attraction_id));
        """)
        cols={r[1] for r in c.execute("PRAGMA table_info(attractions)")}
        if "image_url" not in cols: c.execute("ALTER TABLE attractions ADD COLUMN image_url TEXT NOT NULL DEFAULT ''")
        if "longitude" not in cols: c.execute("ALTER TABLE attractions ADD COLUMN longitude REAL")
        if "latitude" not in cols: c.execute("ALTER TABLE attractions ADD COLUMN latitude REAL")
        if "opens_at" not in cols: c.execute("ALTER TABLE attractions ADD COLUMN opens_at TEXT NOT NULL DEFAULT ''")
        if "closes_at" not in cols: c.execute("ALTER TABLE attractions ADD COLUMN closes_at TEXT NOT NULL DEFAULT ''")
        plan_cols={r[1] for r in c.execute("PRAGMA table_info(plans)")}
        if "start_time" not in plan_cols: c.execute("ALTER TABLE plans ADD COLUMN start_time TEXT NOT NULL DEFAULT '09:00'")
        if "origin_longitude" not in plan_cols: c.execute("ALTER TABLE plans ADD COLUMN origin_longitude REAL")
        if "origin_latitude" not in plan_cols: c.execute("ALTER TABLE plans ADD COLUMN origin_latitude REAL")
        if "route_mode" not in plan_cols: c.execute("ALTER TABLE plans ADD COLUMN route_mode TEXT NOT NULL DEFAULT 'transit'")
        if "extra_cost" not in plan_cols: c.execute("ALTER TABLE plans ADD COLUMN extra_cost REAL NOT NULL DEFAULT 0")
        for place,(lon,lat) in ATTRACTION_COORDS.items():
            c.execute("UPDATE attractions SET longitude=?,latitude=? WHERE name=? AND (longitude IS NULL OR latitude IS NULL)",(lon,lat,place))
        c.executescript("CREATE INDEX IF NOT EXISTS idx_attractions_city ON attractions(city); CREATE INDEX IF NOT EXISTS idx_attractions_category ON attractions(category); CREATE INDEX IF NOT EXISTS idx_plans_travel_date ON plans(travel_date); CREATE INDEX IF NOT EXISTS idx_plan_items_plan_order ON plan_items(plan_id,sort_order);")
        if c.execute("SELECT COUNT(*) FROM attractions").fetchone()[0] == 0:
            seed=[
                ("黄鹤楼", "武汉", "历史人文", 70, 2.5, "登楼远眺长江与武汉三镇，建议清晨或傍晚游览。", "https://commons.wikimedia.org/wiki/Special:FilePath/20240621_Yellow_Crane_Tower.jpg"),
                ("湖北省博物馆", "武汉", "博物馆", 0, 3, "预约参观曾侯乙编钟等馆藏，建议预留半天。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Hubei_Provincial_Museum.JPG'),
                ("东湖绿道", "武汉", "自然风光", 0, 3, "湖光山色与骑行步道相连，适合轻松漫游。", "https://commons.wikimedia.org/wiki/Special:FilePath/Wuhan_East_Lake_02.jpg"),
                ("户部巷", "武汉", "美食街区", 0, 1.5, "汇集武汉小吃，可与黄鹤楼安排在同一天。", "https://commons.wikimedia.org/wiki/Special:FilePath/Hubu_Alley,_Wuchang,_Wuhan,_Hubei,_China,_430000_-_panoramio_(45).jpg"),
                ("归元禅寺", "武汉", "历史人文", 10, 1.5, "武汉著名佛教寺院，环境清幽。", "https://commons.wikimedia.org/wiki/Special:FilePath/Guiyuan_temple_Wuhan1.jpg"),
                ("故宫博物院", "北京", "历史人文", 60, 3.5, "提前通过官方渠道预约；沿中轴线由午门向神武门参观，周一通常闭馆。", "https://commons.wikimedia.org/wiki/Special:FilePath/Forbidden_City,_Beijing.jpg"),
                ("天坛公园", "北京", "历史人文", 34, 2.5, "建议购买联票并由南门入园，游览祈年殿与圜丘坛。", "https://commons.wikimedia.org/wiki/Special:FilePath/Temple_of_Heaven_Beijing.JPG"),
                ("颐和园", "北京", "园林风光", 30, 3.5, "园区较大，建议由北宫门入、东宫门出，预留半天。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Summer_Palace,_Beijing.jpg'),
                ("八达岭长城", "北京", "自然人文", 40, 4, "提前预约门票与交通，穿舒适鞋并预留往返时间。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Badaling_-_Great_Wall_of_China.jpg'),
                ("外滩", "上海", "城市风光", 0, 1.5, "傍晚沿黄浦江步行欣赏浦东天际线，留意天气和江风。", "https://commons.wikimedia.org/wiki/Special:FilePath/ShanghaiBund.jpg"),
                ("豫园", "上海", "园林人文", 40, 2, "可与城隍庙商圈安排在一起，节假日错峰入园。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Shanghai_Yuyuan.JPG'),
                ("上海博物馆（人民广场馆）", "上海", "博物馆", 0, 3, "按官方渠道预约入馆，重点展厅可预留半天。", ''),
                ("上海迪士尼乐园", "上海", "主题乐园", 475, 8, "按官方渠道购票并查看当日运营时间，尽早入园规划项目。", 'https://commons.wikimedia.org/wiki/Special:FilePath/上海迪士尼.jpg'),
            ]
            c.executemany("INSERT INTO attractions(name,city,category,ticket,visit_hours,description,image_url) VALUES(?,?,?,?,?,?,?)", seed)
            today=date.today()
            recs=[
              ("北京经典三日游", "北京", today.replace(day=min(today.day,28)).isoformat(), 600, "D1 故宫—景山；D2 天坛—前门；D3 颐和园。长城建议单独安排一天。",[6,7,8]),
              ("上海城市漫游两日", "上海", today.replace(day=min(today.day,28)).isoformat(), 600, "D1 豫园—外滩（日落后看夜景）；D2 上海博物馆。迪士尼建议另安排整天。",[11,10,12]),
              ("武汉山水人文一日", "武汉", today.replace(day=min(today.day,28)).isoformat(), 300, "上午省博物馆（提前预约），下午东湖；黄鹤楼与户部巷可安排另一天。",[2,3]),
            ]
            for title,city,day,budget,notes,ids in recs:
                pid=c.execute("INSERT INTO plans(title,city,travel_date,budget,notes) VALUES(?,?,?,?,?)",(title,city,day,budget,notes)).lastrowid
                c.executemany("INSERT INTO plan_items(plan_id,attraction_id,sort_order) VALUES(?,?,?)",[(pid,i,n) for n,i in enumerate(ids)])
        else:
            # Existing databases receive the newer city sample data without duplicating existing rows.
            seed=[
                ("故宫博物院", "北京", "历史人文", 60, 3.5, "提前通过官方渠道预约；沿中轴线由午门向神武门参观，周一通常闭馆。", "https://commons.wikimedia.org/wiki/Special:FilePath/Forbidden_City,_Beijing.jpg"),
                ("天坛公园", "北京", "历史人文", 34, 2.5, "建议购买联票并由南门入园，游览祈年殿与圜丘坛。", "https://commons.wikimedia.org/wiki/Special:FilePath/Temple_of_Heaven_Beijing.JPG"),
                ("颐和园", "北京", "园林风光", 30, 3.5, "园区较大，建议由北宫门入、东宫门出，预留半天。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Summer_Palace,_Beijing.jpg'),
                ("八达岭长城", "北京", "自然人文", 40, 4, "提前预约门票与交通，穿舒适鞋并预留往返时间。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Badaling_-_Great_Wall_of_China.jpg'),
                ("外滩", "上海", "城市风光", 0, 1.5, "傍晚沿黄浦江步行欣赏浦东天际线，留意天气和江风。", "https://commons.wikimedia.org/wiki/Special:FilePath/ShanghaiBund.jpg"),
                ("豫园", "上海", "园林人文", 40, 2, "可与城隍庙商圈安排在一起，节假日错峰入园。", 'https://commons.wikimedia.org/wiki/Special:FilePath/Shanghai_Yuyuan.JPG'),
                ("上海博物馆（人民广场馆）", "上海", "博物馆", 0, 3, "按官方渠道预约入馆，重点展厅可预留半天。", ''),
                ("上海迪士尼乐园", "上海", "主题乐园", 475, 8, "按官方渠道购票并查看当日运营时间，尽早入园规划项目。", 'https://commons.wikimedia.org/wiki/Special:FilePath/上海迪士尼.jpg'),
            ]
            c.executemany("INSERT OR IGNORE INTO attractions(name,city,category,ticket,visit_hours,description,image_url) VALUES(?,?,?,?,?,?,?)",seed)
            c.execute("UPDATE attractions SET image_url='https://commons.wikimedia.org/wiki/Special:FilePath/Wuhan_East_Lake_02.jpg' WHERE name='东湖绿道' AND image_url=''")
            c.execute("UPDATE attractions SET image_url='https://commons.wikimedia.org/wiki/Special:FilePath/20240621_Yellow_Crane_Tower.jpg' WHERE name='黄鹤楼' AND image_url=''")
            for nm,url in [("湖北省博物馆","Hubei_Provincial_Museum.JPG"),("户部巷","Hubu_Alley,_Wuchang,_Wuhan,_Hubei,_China,_430000_-_panoramio_(45).jpg"),("归元禅寺","Guiyuan_temple_Wuhan1.jpg"),("颐和园","Summer_Palace,_Beijing.jpg"),("八达岭长城","Badaling_-_Great_Wall_of_China.jpg"),("豫园","Shanghai_Yuyuan.JPG"),("上海迪士尼乐园","上海迪士尼.jpg")]: c.execute("UPDATE attractions SET image_url=? WHERE name=? AND image_url=''",("https://commons.wikimedia.org/wiki/Special:FilePath/"+url,nm))
            for title,city,budget,notes,names in [
                ("北京经典三日游","北京",600,"D1 故宫—景山；D2 天坛—前门；D3 颐和园。八达岭长城建议单独安排一天。",["故宫博物院","天坛公园","颐和园"]),
                ("上海城市漫游两日","上海",600,"D1 豫园—外滩（日落后看夜景）；D2 上海博物馆。迪士尼建议另安排整天。",["豫园","外滩","上海博物馆（人民广场馆）"]),
                ("武汉山水人文一日","武汉",300,"上午省博物馆（提前预约），下午东湖；黄鹤楼与户部巷可安排另一天。",["湖北省博物馆","东湖绿道"]),
            ]:
                if not c.execute("SELECT 1 FROM plans WHERE title=?",(title,)).fetchone():
                    pid=c.execute("INSERT INTO plans(title,city,travel_date,budget,notes) VALUES(?,?,?,?,?)",(title,city,date.today().isoformat(),budget,notes)).lastrowid
                    ids=[r[0] for n in names if (r:=c.execute("SELECT id FROM attractions WHERE name=?",(n,)).fetchone())]
                    c.executemany("INSERT INTO plan_items(plan_id,attraction_id,sort_order) VALUES(?,?,?)",[(pid,i,k) for k,i in enumerate(ids)])
        for place,(lon,lat) in ATTRACTION_COORDS.items():
            c.execute("UPDATE attractions SET longitude=?,latitude=? WHERE name=? AND (longitude IS NULL OR latitude IS NULL)",(lon,lat,place))


def e(v): return html.escape(str(v if v is not None else ""), quote=True)
def money(v):
    amount=float(v)
    return f"¥{amount:,.0f}" if amount.is_integer() else f"¥{amount:,.2f}"


def distance_km(a, b):
    """Great-circle distance for route ordering; the schedule adds an urban-road factor."""
    if None in (a["longitude"], a["latitude"], b["longitude"], b["latitude"]):
        return None
    lat1, lat2 = math.radians(a["latitude"]), math.radians(b["latitude"])
    dlat = lat2 - lat1
    dlon = math.radians(b["longitude"] - a["longitude"])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(h)))


def optimize_stops(conn, plan_id, origin=None):
    stops = read_stops(conn, plan_id)
    if len(stops) < 2 or any(x["longitude"] is None or x["latitude"] is None for x in stops):
        return stops
    remaining = list(stops)
    ordered = []
    if origin is None:
        current = remaining.pop(0)
        ordered.append(current)
    else:
        current = origin
    while remaining:
        nearest = min(remaining, key=lambda x: distance_km(current, x))
        ordered.append(nearest)
        remaining.remove(nearest)
        current = nearest
    ordered = improve_route(ordered, origin)
    conn.executemany("UPDATE plan_items SET sort_order=? WHERE plan_id=? AND attraction_id=?", [(i, plan_id, row["id"]) for i, row in enumerate(ordered)])
    return ordered


def improve_route(stops, origin=None):
    """Bounded 2-opt for an open route. Keep the first stop fixed without an origin."""
    if len(stops)<3 or len(stops)>100:
        return list(stops)
    route=list(stops)
    first=0 if origin is not None else 1
    for _ in range(20):
        changed=False
        for i in range(first,len(route)-1):
            for j in range(i+1,len(route)):
                left=route[i-1] if i else origin
                right=route[j+1] if j+1<len(route) else None
                old=(distance_km(left,route[i]) if left is not None else 0)
                new=(distance_km(left,route[j]) if left is not None else 0)
                if right is not None:
                    old+=distance_km(route[j],right)
                    new+=distance_km(route[i],right)
                if new+0.00001<old:
                    route[i:j+1]=reversed(route[i:j+1])
                    changed=True
        if not changed: break
    return route


def read_stops(conn, plan_id):
    """Read the saved order without changing the itinerary."""
    return conn.execute("SELECT a.* FROM plan_items pi JOIN attractions a ON a.id=pi.attraction_id WHERE pi.plan_id=? ORDER BY pi.sort_order,a.id", (plan_id,)).fetchall()


def schedule_stops(stops, mode="transit", start_time="09:00", origin=None):
    """Estimate visits within optional daily opening windows."""
    speeds={"walk":4.5,"car":24.0,"transit":18.0}
    overhead={"walk":0,"car":3,"transit":12}
    mode=mode if mode in speeds else "transit"
    def minutes(value):
        h,m=map(int,value.split(":"))
        if not (0<=h<=23 and 0<=m<=59): raise ValueError
        return h*60+m
    def clock(value): return f"{value//60:02d}:{value%60:02d}"
    try: base=minutes(start_time)
    except (ValueError,AttributeError): base=540
    day,minute,previous,total=1,base,origin,0.0
    last=origin
    for stop in stops:
        leg=distance_km(last,stop) if last is not None else 0
        if leg is not None: total+=leg*1.3
        last=stop
    result=[]
    for stop in stops:
        km=distance_km(previous,stop) if previous is not None else 0
        travel=0 if previous is None else 20 if km is None else 5 if km==0 else max(5,math.ceil(km*1.3/speeds[mode]*60+overhead[mode]))
        try:
            opens=minutes(stop["opens_at"]) if stop["opens_at"] else 0
            closes=minutes(stop["closes_at"]) if stop["closes_at"] else 1440
        except (KeyError,IndexError,ValueError,TypeError): opens,closes=0,1440
        duration=max(1,round(float(stop["visit_hours"])*60))
        def slot(arrival):
            arrival=max(arrival,opens)
            if 720<=arrival<780: arrival=780
            finish=arrival+duration
            if arrival<720<finish: finish+=60
            return arrival,finish
        arrival,finish=slot(minute+travel)
        if finish>closes or finish>1200 or arrival>=1080:
            day+=1
            minute=base
            arrival,finish=slot(base+travel)
        if finish>closes or finish>1200 or arrival>=1080:
            # A visit cannot fit this daily window at the chosen start time.
            result.append({"day":day,"arrival":"待调整","finish":"时间冲突","travel_minutes":travel,"warning":True})
            continue
        result.append({"day":day,"arrival":clock(arrival),"finish":clock(finish),"travel_minutes":travel,"warning":False})
        minute,previous=finish,stop
    return result,round(total,1)


def route_diagram(stops):
    """A coordinate schematic, without a map tile service or API key."""
    points=[(i,a) for i,a in enumerate(stops,1) if a["longitude"] is not None and a["latitude"] is not None]
    if not points:
        return '<section class="soft-panel route-diagram"><h2>路线示意图</h2><p>请先为景点填写坐标。</p></section>'
    mean_lat=sum(a["latitude"] for _,a in points)/len(points)
    factor=max(0.01,math.cos(math.radians(mean_lat)))
    coords=[(a["longitude"]*factor,-a["latitude"]) for _,a in points]
    min_x,max_x=min(x for x,y in coords),max(x for x,y in coords)
    min_y,max_y=min(y for x,y in coords),max(y for x,y in coords)
    scale=min(540/max(max_x-min_x,1e-9),240/max(max_y-min_y,1e-9))
    xy=[(320+(x-(min_x+max_x)/2)*scale,160+(y-(min_y+max_y)/2)*scale) for x,y in coords]
    lines=[]
    for k in range(1,len(points)):
        if points[k][0]==points[k-1][0]+1:
            x1,y1=xy[k-1]; x2,y2=xy[k]
            lines.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#658b76" stroke-width="3"/>')
    markers=''.join(f'<g><title>{e(a["name"])}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="#214f45"/><text x="{x:.1f}" y="{y+4:.1f}" text-anchor="middle" fill="white" font-size="12">{i}</text></g>' for (i,a),(x,y) in zip(points,xy))
    legend=' · '.join(f'{i} {e(a["name"])}' for i,a in points)
    missing='<p>部分景点缺少坐标，相关路段未连线。</p>' if len(points)!=len(stops) else ''
    return f'<section class="soft-panel route-diagram"><h2>路线示意图</h2><p>按景点坐标连接的示意图，不包含道路和实时路况。</p><svg viewBox="0 0 640 320" role="img" aria-label="景点路线示意图"><rect width="640" height="320" rx="12" fill="#edf3ee"/>{"".join(lines)}{markers}</svg><p>{legend}</p>{missing}</section>'


PHOTO_CREDITS = {
    "20240621_Yellow_Crane_Tower.jpg": ("Windmemories · CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:20240621_Yellow_Crane_Tower.jpg"),
    "Wuhan_East_Lake_02.jpg": ("Fxqf · CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Wuhan_East_Lake_02.jpg"),
    "Hubei_Provincial_Museum.JPG": ("风之清扬 · CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Hubei_Provincial_Museum.JPG"),
    "Hubu_Alley,_Wuchang,_Wuhan,_Hubei,_China,_430000_-_panoramio_(45).jpg": ("Panoramio 上传者 · CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Hubu_Alley,_Wuchang,_Wuhan,_Hubei,_China,_430000_-_panoramio_(45).jpg"),
    "Guiyuan_temple_Wuhan1.jpg": ("Gugganij · 按文件页许可", "https://commons.wikimedia.org/wiki/File:Guiyuan_temple_Wuhan1.jpg"),
    "Forbidden_City,_Beijing.jpg": ("World3000 · CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Forbidden_City,_Beijing.jpg"),
    "Temple_of_Heaven_Beijing.JPG": ("Agarnier1 · CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Temple_of_Heaven_Beijing.JPG"),
    "Summer_Palace,_Beijing.jpg": ("Lettucecup · CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Summer_Palace,_Beijing.jpg"),
    "Badaling_-_Great_Wall_of_China.jpg": ("Marek Śliwecki · CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Badaling_-_Great_Wall_of_China.jpg"),
    "ShanghaiBund.jpg": ("Justin Talbot-Jones · CC BY 2.0", "https://commons.wikimedia.org/wiki/File:ShanghaiBund.jpg"),
    "Shanghai_Yuyuan.JPG": ("Don-kun · CC BY 3.0", "https://commons.wikimedia.org/wiki/File:Shanghai_Yuyuan.JPG"),
    "上海迪士尼.jpg": ("Csiiiyu · CC0 1.0", "https://commons.wikimedia.org/wiki/File:上海迪士尼.jpg"),
}


def photo_credit(image_url):
    filename = unquote(urlparse(image_url).path.rsplit("/", 1)[-1])
    return PHOTO_CREDITS.get(filename, ("图片来源", "https://commons.wikimedia.org/"))


def parse_xlsx(payload):
    """Read values from the first worksheet of a small, macro-free XLSX file."""
    ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main","r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships","p":"http://schemas.openxmlformats.org/package/2006/relationships"}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        if sum(x.file_size for x in z.infolist())>12_000_000: raise ValueError("Excel 解压后超过 12 MB，已拒绝处理。")
        workbook=ET.fromstring(z.read("xl/workbook.xml")); sheet=workbook.find("m:sheets/m:sheet",ns)
        if sheet is None: raise ValueError("Excel 文件没有工作表。")
        rels=ET.fromstring(z.read("xl/_rels/workbook.xml.rels")); rid=sheet.attrib.get("{"+ns["r"]+"}id")
        rel=next((x for x in rels.findall("p:Relationship",ns) if x.attrib.get("Id")==rid),None)
        if rel is None: raise ValueError("无法读取 Excel 首个工作表。")
        target=rel.attrib.get("Target","").lstrip("/")
        sheet_path=target if target.startswith("xl/") else "xl/"+target
        if ".." in Path(sheet_path).parts or sheet_path not in z.namelist(): raise ValueError("Excel 工作表路径无效。")
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            sx=ET.fromstring(z.read("xl/sharedStrings.xml"))
            strings=["".join(t.text or "" for t in si.findall(".//m:t",ns)) for si in sx.findall("m:si",ns)]
        root=ET.fromstring(z.read(sheet_path)); rows=[]
        for row in root.findall(".//m:sheetData/m:row",ns):
            vals=[]
            for cell in row.findall("m:c",ns):
                ref=cell.attrib.get("r",""); letters="".join(ch for ch in ref if ch.isalpha()); idx=0
                for ch in letters: idx=idx*26+ord(ch.upper())-64
                idx=max(idx-1,0)
                while len(vals)<=idx: vals.append("")
                typ=cell.attrib.get("t"); v=cell.find("m:v",ns)
                if typ=="inlineStr": value="".join(t.text or "" for t in cell.findall(".//m:t",ns))
                elif v is None: value=""
                elif typ=="s": value=strings[int(v.text)]
                else: value=v.text or ""
                vals[idx]=value
            rows.append(vals)
    if not rows: raise ValueError("Excel 工作表为空。")
    headers=[v.strip() for v in rows[0]]
    return headers,[{headers[i]:row[i].strip() if i<len(row) else "" for i in range(len(headers)) if headers[i]} for row in rows[1:] if any(v.strip() for v in row)]


def page(title, content, message="", extra_scripts=""):
    extra_scripts='<script defer src="/static/ui.js"></script>'+extra_scripts
    note = f'<div class="flash flash-success">{e(message)}</div>' if message else ""
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="轻行程旅游路线规划系统"><title>{e(title)} · 轻行程</title><link rel="stylesheet" href="/static/style.css"></head><body>
    <header class="topbar"><a class="brand" href="/"><span class="brand-mark">行</span><span>轻行程<small>TRIP PLANNER</small></span></a><nav><a href="/">概览</a><a href="/attractions">景点库</a><a href="/recommendations">景点推荐</a><a href="/plans">我的行程</a><a href="/analytics">数据分析</a></nav><a class="button button-primary nav-cta" href="/plans/new">＋ 新建行程</a></header><main class="container">{note}{content}</main><footer><span>轻行程 · 让每一次出发都清清楚楚</span><span>专业方向综合实践 · Python + SQLite</span></footer>{extra_scripts}</body></html>'''


class Handler(BaseHTTPRequestHandler):
    server_version = "QingTrip/1.0"

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")

    def send(self, body, status=200, content_type="text/html; charset=utf-8"):
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(raw))); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' https://commons.wikimedia.org https://upload.wikimedia.org data:"); self.end_headers(); self.wfile.write(raw)

    def redirect(self, path):
        self.send_response(303); self.send_header("Location", path); self.end_headers()

    def fields(self):
        n = min(int(self.headers.get("Content-Length", "0") or 0), 1_000_000)
        raw = self.rfile.read(n).decode("utf-8", "replace")
        return parse_qs(raw, keep_blank_values=True)

    def multipart_fields(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 3_200_000:
            raise ValueError("表单大小无效；单张图片限制为 3 MB。")
        raw = self.rfile.read(length)
        headers = f"Content-Type: {self.headers.get('Content-Type', '')}\r\nMIME-Version: 1.0\r\n\r\n".encode("ascii", "replace")
        message = BytesParser(policy=email_policy).parsebytes(headers + raw)
        fields, files = {}, {}
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            payload = part.get_payload(decode=True) or b""
            filename = part.get_filename()
            if filename:
                if payload:
                    files[name] = (Path(filename).name, payload)
            else:
                charset = part.get_content_charset() or "utf-8"
                fields.setdefault(name, []).append(payload.decode(charset, "replace"))
        return fields, files

    def store_image(self, upload):
        filename, payload = upload
        ext = Path(filename).suffix.lower()
        signatures = {".jpg": payload.startswith(b"\xff\xd8\xff"), ".jpeg": payload.startswith(b"\xff\xd8\xff"), ".png": payload.startswith(b"\x89PNG\r\n\x1a\n"), ".webp": payload.startswith(b"RIFF") and payload[8:12] == b"WEBP"}
        if len(payload) > 3_000_000 or ext not in signatures or not signatures[ext]:
            raise ValueError("图片格式无效或超过 3 MB；请上传真实的 JPG、PNG 或 WebP 图片。")
        UPLOADS.mkdir(parents=True, exist_ok=True)
        stored = f"{uuid.uuid4().hex}{ext}"
        (UPLOADS / stored).write_bytes(payload)
        return "/uploads/" + stored

    def val(self, form, name, default=""):
        return form.get(name, [default])[0].strip()

    def do_GET(self):
        u = urlparse(self.path); path = u.path; q = parse_qs(u.query)
        if path.startswith("/uploads/"):
            name = Path(path).name
            file = UPLOADS / name
            mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(file.suffix.lower())
            if mime and file.is_file(): return self.send(file.read_bytes(), content_type=mime)
            return self.send("Not found",404,"text/plain; charset=utf-8")
        if path.startswith("/static/"):
            name = Path(path.removeprefix("/static/")).name
            file = STATIC / name
            if file.is_file():
                content_type="text/css; charset=utf-8" if name.endswith(".css") else "application/javascript; charset=utf-8" if name.endswith(".js") else "application/octet-stream"
                return self.send(file.read_bytes(), content_type=content_type)
        if path.startswith("/images/"):
            name=Path(path).name; file=BASE/"static"/"images"/name
            if file.is_file(): return self.send(file.read_bytes(),content_type="image/jpeg")
            return self.send("Not found",404,"text/plain")
            return self.send("Not found", 404, "text/plain")
        with db() as c:
            if path=="/recommendations":
                city=self.val(q,"city")[:40]; category=self.val(q,"category")[:30]; limit=self.val(q,"budget","200")
                try: ceiling=float(limit)
                except ValueError: ceiling=-1
                if not 0<=ceiling<=100000: ceiling=200; limit="200"
                cities=c.execute("SELECT DISTINCT city FROM attractions ORDER BY city").fetchall()
                categories=c.execute("SELECT DISTINCT category FROM attractions ORDER BY category").fetchall()
                city_opts=''.join(f'<option value="{e(r["city"])}" {"selected" if city==r["city"] else ""}>{e(r["city"])}</option>' for r in cities)
                cat_opts=''.join(f'<option value="{e(r["category"])}" {"selected" if category==r["category"] else ""}>{e(r["category"])}</option>' for r in categories)
                sql="SELECT * FROM attractions WHERE ticket<=?"; args=[ceiling]
                if city: sql+=" AND city=?"; args.append(city)
                if category: sql+=" AND category=?"; args.append(category)
                rows=c.execute(sql+" ORDER BY ticket,visit_hours,name LIMIT 30",args).fetchall()
                items=''.join(f'<article class="soft-panel"><span class="city-tag">{e(a["city"])}</span><h3>{e(a["name"])}</h3><p>{e(a["category"])} · {a["visit_hours"]} 小时 · {money(a["ticket"])}</p><a class="text-link" href="/attractions/add-to-plan?id={a["id"]}">加入行程 →</a></article>' for a in rows) or '<p>没有符合条件的景点，请调整筛选条件。</p>'
                content=f'''<section class="page-heading"><div><span class="eyebrow">TRIP IDEAS</span><h1>景点推荐</h1><p>按城市、兴趣类别与单站门票上限筛选，优先展示票价较低的景点，最多 30 条。</p></div></section>
                <form class="form-card" method="get"><div class="form-grid"><label>城市<select name="city"><option value="">全部城市</option>{city_opts}</select></label>
                <label>兴趣类别<select name="category"><option value="">全部类别</option>{cat_opts}</select></label><label>单站门票上限（元）<input name="budget" type="number" min="0" max="100000" step="0.01" value="{e(limit)}" required></label></div>
                <div class="form-actions"><button class="button button-primary">筛选推荐</button></div></form><div class="recommend-grid">{items}</div>'''
                return self.send(page("景点推荐",content))
            export=re.fullmatch(r"/plans/(\d+)/export",path)
            if export:
                pid=int(export.group(1)); plan=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone()
                if not plan: return self.not_found()
                stops=read_stops(c,pid)
                origin={"longitude":plan["origin_longitude"],"latitude":plan["origin_latitude"]} if plan["origin_longitude"] is not None and plan["origin_latitude"] is not None else None
                timeline,_=schedule_stops(stops,plan["route_mode"],plan["start_time"],origin)
                output=io.StringIO(newline=""); writer=csv.writer(output)
                writer.writerow(["行程","日期","第几天","顺序","景点","到达","结束","门票","游览小时"])
                def safe(value):
                    value=str(value)
                    return "'"+value if value.lstrip().startswith(("=","+","-","@","\t","\r")) else value
                for i,(a,t) in enumerate(zip(stops,timeline),1):
                    writer.writerow([safe(plan["title"]),plan["travel_date"],t["day"],i,safe(a["name"]),t["arrival"],t["finish"],a["ticket"],a["visit_hours"]])
                raw=("\ufeff"+output.getvalue()).encode("utf-8")
                self.send_response(200); self.send_header("Content-Type","text/csv; charset=utf-8")
                self.send_header("Content-Disposition",f'attachment; filename="trip-{pid}.csv"')
                self.send_header("Content-Length",str(len(raw))); self.send_header("X-Content-Type-Options","nosniff"); self.end_headers(); self.wfile.write(raw); return
            if path == "/navigate":
                aid=q.get("id",[""])[0]
                attraction=c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone()
                if not attraction: return self.not_found()
                if attraction["longitude"] is None or attraction["latitude"] is None:
                    content=f'''<section class="page-heading"><div><span class="eyebrow">NAVIGATION</span><h1>前往 {e(attraction["name"])}</h1><p>{e(attraction["city"])} · 此景点尚未设置地图坐标。</p></div><a class="text-link" href="/attractions/{attraction["id"]}/edit">编辑景点坐标</a></section><div class="nav-help"><p>请在编辑页填写该地点的高德坐标（GCJ-02，经度和纬度）。坐标可从高德地图开放平台的坐标拾取器获取。</p></div>'''
                    return self.send(page("景点导航",content))
                content=f'''<section class="page-heading"><div><span class="eyebrow">NAVIGATION</span><h1>导航到 {e(attraction["name"])}</h1><p>⌖ {e(attraction["city"])} · 选择当前位置后，前往高德地图查看路线和预计耗时。</p></div><a class="text-link" href="/attractions">← 返回景点库</a></section><section class="nav-panel" data-lon="{attraction["longitude"]}" data-lat="{attraction["latitude"]}" data-name="{e(attraction["name"])}" data-city="{e(attraction["city"])}"><div class="nav-panel-icon">⌖</div><div class="nav-panel-copy"><h2>从你现在的位置出发</h2><p id="location-status">点击下方按钮授权浏览器获取当前位置。位置只用于生成导航链接。</p></div><button class="button button-primary" id="locate-start" type="button">获取当前位置</button><div id="nav-error" class="nav-error" role="status"></div><div id="nav-options" class="nav-options" hidden></div></section><p class="nav-disclaimer">预计耗时、路况和公交班次由高德地图实时计算并显示；需要网络连接。步行、驾车、公交三种方式均可选择。手机浏览器可继续打开高德地图 App 开始导航。</p>'''
                return self.send(page("景点导航",content,extra_scripts='<script defer src="/static/navigation.js"></script>'))
            if path == "/":
                stats = [c.execute("SELECT COUNT(*) FROM attractions").fetchone()[0], c.execute("SELECT COUNT(DISTINCT city) FROM attractions").fetchone()[0], c.execute("SELECT COUNT(*) FROM plans").fetchone()[0], c.execute("SELECT COALESCE(AVG(ticket),0) FROM attractions").fetchone()[0]]
                recent = c.execute("SELECT * FROM plans ORDER BY created_at DESC,id DESC LIMIT 3").fetchall(); popular = c.execute("SELECT city,COUNT(*) total FROM attractions GROUP BY city ORDER BY total DESC,city LIMIT 5").fetchall()
                cards = ''.join(f'<a class="plan-card" href="/plans/{p["id"]}"><div class="plan-card-top"><span class="city-tag">⌖ {e(p["city"])}</span><span class="arrow-circle">↗</span></div><h3>{e(p["title"])}</h3><p>{e(p["travel_date"])} · 预算 {money(p["budget"])}</p><div class="plan-progress"><span></span><small>查看行程安排</small></div></a>' for p in recent)
                if not cards: cards='<div class="empty-card"><span class="empty-icon">✳</span><div><strong>还没有行程计划</strong><p>从选一个目的地开始，安排属于你的旅行。</p></div><a class="button button-primary" href="/plans/new">创建第一条行程</a></div>'
                cities=''.join(f'<div class="city-row"><span class="city-dot">{i}</span><strong>{e(x["city"])}</strong><span class="city-bar"><i style="width:{min(x["total"]*16,100)}%"></i></span><small>{x["total"]} 个景点</small></div>' for i,x in enumerate(popular,1)) or '<p class="muted">添加景点后将在此展示。</p>'
                stat_labels=['已收录景点','目的地城市','已规划行程','平均景点门票']; stat_units=[' 个',' 座',' 条','']; stat_icons=['◉','⌖','↗','¥']
                stat_cards=''.join(f'<div class="stat-card"><span>{stat_labels[i]}</span><strong>{money(v) if i==3 else str(v)+stat_units[i]}</strong><i>{stat_icons[i]}</i></div>' for i,v in enumerate(stats))
                guides=c.execute("SELECT * FROM plans ORDER BY CASE city WHEN '北京' THEN 1 WHEN '上海' THEN 2 ELSE 3 END,id LIMIT 3").fetchall()
                guide_cards=''.join(f'<a class="guide-card" href="/plans/{p["id"]}"><span class="city-tag">{e(p["city"])}</span><h3>{e(p["title"])}</h3><p>{e(p["notes"])}</p><b>查看推荐路线 →</b></a>' for p in guides)
                content=f'''<section class="hero"><div class="hero-copy"><span class="eyebrow">TRAVEL, LIGHTLY</span><h1>把想去的地方，<br>变成一段好行程。</h1><p>收藏景点、估算门票、整理每日安排。轻一点规划，放心去出发。</p><div class="hero-actions"><a class="button button-light" href="/plans/new">开始规划 <span>→</span></a><a class="text-link" href="/attractions">逛逛景点库　↗</a></div></div><div class="hero-art" aria-hidden="true"><div class="sun"></div><div class="hill hill-back"></div><div class="hill hill-front"></div><div class="route-line"></div><div class="pin pin-one">✦</div><div class="pin pin-two">⌖</div><div class="art-note">慢慢走<br>好好看</div></div><div class="hero-index">01 <i></i> PLAN YOUR NEXT TRIP</div></section><section class="stats-grid">{stat_cards}</section><section class="section-heading"><div><span class="eyebrow">EDITOR'S ROUTES</span><h2>提前为你规划的推荐路线</h2><p>覆盖北京、上海与武汉，打开路线即可查看景点顺序和实用攻略。</p></div><a class="text-link" href="/plans">全部行程 →</a></section><div class="guide-grid">{guide_cards}</div><section class="section-heading section-gap"><div><span class="eyebrow">YOUR SPACE</span><h2>最近的行程</h2><p>你保存的行程会显示在这里。</p></div></section><div class="plan-grid">{cards}</div><section class="bottom-grid"><div class="soft-panel"><div class="panel-title"><div><span class="eyebrow">DESTINATIONS</span><h2>景点分布城市</h2></div><a href="/analytics">查看分析 ↗</a></div>{cities}</div><div class="quote-panel"><div class="quote-mark">“</div><blockquote>旅行不是为了抵达某处，<br>而是为了看见新的风景。</blockquote><span>轻行程 · 出发灵感</span><div class="quote-stamp">GO<br>OUT</div></div></section>'''
                return self.send(page("行程概览",content))
            if path == "/attractions":
                term=self.val(q,"q")[:60]; city=self.val(q,"city")[:40]; sql="SELECT * FROM attractions WHERE 1=1"; args=[]
                if term: sql+=" AND (name LIKE ? OR description LIKE ?)"; args += [f"%{term}%",f"%{term}%"]
                if city: sql+=" AND city=?"; args.append(city)
                rows=c.execute(sql+" ORDER BY city,name",args).fetchall(); cities=c.execute("SELECT DISTINCT city FROM attractions ORDER BY city").fetchall()
                options=''.join(f'<option value="{e(x["city"])}" {"selected" if city==x["city"] else ""}>{e(x["city"])}</option>' for x in cities)
                bulk_plans=c.execute("SELECT id,title,travel_date,city,start_time FROM plans ORDER BY travel_date DESC,id DESC").fetchall()
                bulk_options=''.join(f'<option value="{p["id"]}" data-city="{e(p["city"])}" data-start="{e(p["start_time"] or "09:00")}">{e(p["city"])} · {e(p["title"])} · {e(p["travel_date"])}</option>' for p in bulk_plans)
                bulk_default="existing" if bulk_plans else "new"
                bulk_form=f'''<form id="bulk-plan-form" class="bulk-plan-panel" method="post" action="/plans/add-attractions"><div class="bulk-plan-heading"><div><strong>批量加入并规划行程</strong><p>先勾选 1–100 个同一城市的景点。</p></div><span id="bulk-selected-count">已选 0 个</span></div><div class="bulk-plan-controls"><label>加入方式<select name="mode" id="bulk-mode"><option value="existing" {"selected" if bulk_default=="existing" else ""}>加入已有行程</option><option value="new" {"selected" if bulk_default=="new" else ""}>创建新行程</option></select></label><label id="bulk-plan-picker">已有行程<select name="plan_id" id="bulk-plan-id" {"required" if bulk_default=="existing" else "disabled"}>{bulk_options}</select></label><div id="bulk-new-fields" class="bulk-new-fields" {"hidden" if bulk_default=="existing" else ""}><label>新行程名称<input name="title" maxlength="80" value="轻松一日游" required disabled></label><label>出行日期<input type="date" name="travel_date" min="{date.today().isoformat()}" value="{date.today().isoformat()}" required disabled></label><label>预算（元）<input type="number" name="budget" min="0" step="1" value="1000" required disabled></label></div><label>计划开始时间<input type="time" name="start_time" value="09:00" required></label><label>交通方式<select name="route_mode"><option value="transit">公共交通</option><option value="walk">步行</option><option value="car">驾车</option></select></label><input type="hidden" name="origin_longitude" id="bulk-origin-longitude"><input type="hidden" name="origin_latitude" id="bulk-origin-latitude"><button class="button button-primary" type="submit">批量加入并自动规划</button><button class="button button-outline" type="button" id="bulk-current-location">按当前位置批量加入并规划</button><span id="bulk-plan-status" role="status"></span></div></form>'''
                cards=''.join(f'''<article class="attraction-card"><div class="attraction-visual image-visual">{f'<img src="{e(a["image_url"])}" alt="{e(a["name"])}实景照片" loading="lazy">' if a["image_url"] else ''}{f'<a class="photo-credit" href="{e(photo_credit(a["image_url"])[1])}" target="_blank" rel="noopener">{e(photo_credit(a["image_url"])[0])}</a>' if a["image_url"] and not a["image_url"].startswith("/uploads/") else ''}<span>{e(a["category"])}</span><b>{e(a["city"])}</b></div><div class="attraction-body"><div class="attraction-title"><h3>{e(a["name"])}</h3><span>{money(a["ticket"])}</span></div><p>{e(a["description"]) or '还没有景点介绍。'}</p><div class="attraction-meta"><span>◷ {a["visit_hours"]} 小时</span><span>⌖ {e(a["city"])}</span><label class="bulk-pick"><input type="checkbox" form="bulk-plan-form" name="attraction_ids" value="{a["id"]}" data-city="{e(a["city"])}">选入批量行程</label></div><div class="card-actions"><a class="add-place-link" href="/attractions/add-to-plan?id={a["id"]}">＋ 加入行程</a><a class="nav-card-link" href="/navigate?id={a["id"]}">导航</a><a href="/attractions/{a["id"]}/edit">编辑</a><form method="post" action="/attractions/{a["id"]}/delete" data-confirm="确定删除这个景点吗？"><button class="link-danger">删除</button></form></div></div></article>''' for i,a in enumerate(rows)) or '<div class="empty-card full-width"><div><strong>没有找到景点</strong><p>调整筛选条件，或添加一个新景点。</p></div><a class="button button-primary" href="/attractions/new">添加景点</a></div>'
                msg=e(q.get("message",[""])[0]);
                return self.send(page("景点库",f'<section class="page-heading"><div><span class="eyebrow">PLACES TO GO</span><h1>景点库</h1><p>把感兴趣的地方收集起来，为下一段旅程做准备。</p></div><div class="heading-actions"><a class="button button-outline" href="/attractions/import">⇧ 批量导入</a><a class="button button-primary" href="/attractions/new">＋ 添加景点</a></div></section>{f"<div class=\"flash flash-success\">{msg}</div>" if msg else ""}<form class="filter-bar"><label class="search-field"><span>⌕</span><input name="q" value="{e(term)}" placeholder="搜索景点名称或介绍"></label><select name="city"><option value="">全部城市</option>{options}</select><button class="button button-dark">筛选</button></form>{bulk_form}<div class="attraction-grid">{cards}</div>',extra_scripts='<script defer src="/static/attraction-bulk.js"></script>'))
            if path=="/attractions/import":
                return self.send(page("批量导入景点",'''<section class="page-heading"><div><span class="eyebrow">BULK IMPORT</span><h1>批量导入景点</h1><p>支持 Excel 工作簿（.xlsx）或 UTF-8 CSV。重复景点会自动跳过。</p></div><a class="text-link" href="/attractions">← 返回景点库</a></section><div class="import-help"><strong>表格列格式</strong><p>必需列：name, city。可选列：category, ticket, visit_hours, description, image_url, longitude, latitude。</p><p>经纬度请使用高德 GCJ-02 坐标并同时填写；系统单次最多接收 1 MB、5000 条记录。</p></div><form class="form-card" method="post" enctype="multipart/form-data" action="/attractions/import"><label class="upload-label">选择 Excel 或 CSV 文件<input type="file" name="file" accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv" required></label><div class="form-actions"><button class="button button-primary">校验并导入</button></div></form>'''))
            if path == "/attractions/add-to-plan":
                aid=q.get("id",[""])[0]; attraction=c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone()
                if not attraction: return self.not_found()
                plans=c.execute("SELECT id,title,travel_date,start_time FROM plans WHERE city=? ORDER BY travel_date DESC,id DESC",(attraction["city"],)).fetchall()
                plan_options=''.join(f'<option value="{p["id"]}" data-start="{e(p["start_time"] or "09:00")}">{e(p["title"])} · {e(p["travel_date"])} · {e(p["start_time"] or "09:00")}</option>' for p in plans)
                default_start=plans[0]["start_time"] if plans else "09:00"
                existing=f'''<form class="form-card add-to-plan-form" method="post" action="/plans/add-attraction"><input type="hidden" name="attraction_id" value="{attraction["id"]}"><input type="hidden" name="mode" value="existing"><h2>加入已有行程</h2><label>选择同城行程<select name="plan_id" required data-sync-start>{plan_options}</select></label><label>计划开始时间<input type="time" name="start_time" value="{e(default_start)}" required></label><div class="form-actions"><button class="button button-primary">加入并按时间重排路线</button></div></form>''' if plans else f'<section class="form-card"><h2>还没有{e(attraction["city"])}行程</h2><p>可直接创建一条新行程。</p></section>'
                content=f'''<section class="page-heading"><div><span class="eyebrow">ADD TO ITINERARY</span><h1>把 {e(attraction["name"])} 加入行程</h1><p>{e(attraction["city"])} · 门票 {money(attraction["ticket"])} · 建议游览 {attraction["visit_hours"]} 小时</p></div><a class="text-link" href="/attractions">← 返回景点库</a></section><div class="add-to-plan-grid">{existing}<form class="form-card add-to-plan-form" method="post" action="/plans/add-attraction"><input type="hidden" name="attraction_id" value="{attraction["id"]}"><input type="hidden" name="mode" value="new"><h2>新建行程并加入</h2><label>行程名称<input name="title" required maxlength="80" value="{e(attraction["city"])}轻松一日游"></label><label>出行日期<input type="date" name="travel_date" required min="{date.today().isoformat()}" value="{date.today().isoformat()}"></label><label>计划开始时间<input type="time" name="start_time" value="09:00" required></label><label>计划预算（元）<input type="number" name="budget" min="0" step="1" value="1000"></label><div class="form-actions"><button class="button button-primary">创建行程并自动排程</button></div></form></div>'''
                return self.send(page("加入行程",content))
            if path in ("/attractions/new",) or (path.startswith("/attractions/") and path.endswith("/edit")):
                edit=path!="/attractions/new"; aid=path.split("/")[2] if edit else ""; item=c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone() if edit else None
                if edit and not item: return self.not_found()
                return self.send(page("编辑景点" if edit else "添加景点",self.attraction_form(item)))
            if path == "/plans":
                rows=c.execute("SELECT p.*,COUNT(pi.attraction_id) stops,COALESCE(SUM(a.ticket),0) tickets FROM plans p LEFT JOIN plan_items pi ON p.id=pi.plan_id LEFT JOIN attractions a ON a.id=pi.attraction_id GROUP BY p.id ORDER BY p.travel_date DESC,p.id DESC").fetchall()
                body=''.join(f'<tr><td><a class="table-title" href="/plans/{p["id"]}">{e(p["title"])}</a></td><td><span class="city-tag">⌖ {e(p["city"])}</span></td><td>{e(p["travel_date"])}</td><td>{p["stops"]} 个</td><td>{money(p["tickets"])}</td><td>{money(p["budget"])}</td><td><a class="table-link" href="/plans/{p["id"]}">查看 →</a></td></tr>' for p in rows)
                table=f'<div class="table-wrap"><table><thead><tr><th>行程名称</th><th>目的地</th><th>出行日期</th><th>景点数</th><th>门票合计</th><th>计划预算</th><th></th></tr></thead><tbody>{body}</tbody></table></div>' if rows else '<div class="empty-card"><span class="empty-icon">✳</span><div><strong>行程还空着</strong><p>创建行程后，可以逐个安排想去的景点。</p></div><a class="button button-primary" href="/plans/new">开始规划</a></div>'
                return self.send(page("我的行程",f'<section class="page-heading"><div><span class="eyebrow">TRAVEL NOTES</span><h1>我的行程</h1><p>把路线、时间与预算放在一起，出发前心里有数。</p></div><a class="button button-primary" href="/plans/new">＋ 新建行程</a></section>{table}'))
            if path == "/plans/new":
                cities=c.execute("SELECT DISTINCT city FROM attractions ORDER BY city").fetchall(); city=self.val(q,"city"); opts=''.join(f'<option {"selected" if x["city"]==city else ""}>{e(x["city"])}</option>' for x in cities); attrs=c.execute("SELECT * FROM attractions WHERE city=? ORDER BY name",(city,)).fetchall() if city else []
                picker=''.join(f'<label class="picker-item"><input type="checkbox" name="attractions" value="{a["id"]}"><span class="check-mark">✓</span><span class="picker-copy"><strong>{e(a["name"])}</strong><small>{e(a["category"])} · {a["visit_hours"]} 小时</small></span><b>{money(a["ticket"])}</b></label>' for a in attrs) or '<div class="picker-empty">请先选择城市；若暂无景点，请先到景点库添加。</div>'
                form=f'''<section class="page-heading"><div><span class="eyebrow">MAKE A PLAN</span><h1>规划一段旅程</h1><p>先选好目的地，再把想去的地方加入行程。</p></div><a class="text-link" href="/plans">← 返回行程</a></section><form class="form-card" method="post" action="/plans/new"><div class="form-grid"><label>行程名称 <em>*</em><input name="title" maxlength="80" required placeholder="例如：武汉周末两日游"></label><label>目的地城市 <em>*</em><select name="city" required data-change-city><option value="">请选择城市</option>{opts}</select></label><label>出行日期 <em>*</em><input type="date" name="travel_date" min="{date.today().isoformat()}" required value="{date.today().isoformat()}"></label><label>计划开始时间 <em>*</em><input type="time" name="start_time" required value="09:00"></label><label>计划预算（元）<input type="number" name="budget" min="0" step="1" value="1000"></label><div class="wide picker-box"><div class="picker-heading"><div><strong>安排景点</strong><p>可多选，系统会自动汇总票价和预计游览时间。</p></div><span>{len(attrs)} 个可选</span></div><div class="attraction-picker">{picker}</div></div><label class="wide">备注<textarea name="notes" maxlength="500" rows="3" placeholder="例如：希望节奏轻松，预留午休时间"></textarea></label></div><div class="form-actions"><a class="button button-outline" href="/plans">取消</a><button class="button button-primary">保存行程</button></div></form>'''
                return self.send(page("新建行程",form))
            if path.startswith("/plans/") and path.endswith("/edit") and path.count("/")==3:
                pid=path.split("/")[2]
                p=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone()
                if not p: return self.not_found()
                form=f'''<section class="page-heading"><div><span class="eyebrow">EDIT ITINERARY</span><h1>编辑行程</h1><p>调整出行信息和非门票预算，景点仍保留在原城市。</p></div><a class="text-link" href="/plans/{p["id"]}">← 返回行程</a></section>
                <form class="form-card" method="post" action="/plans/{p["id"]}/edit"><div class="form-grid">
                <label>行程名称<input name="title" maxlength="80" required value="{e(p["title"])}"></label>
                <label>出行日期<input type="date" name="travel_date" required value="{e(p["travel_date"])}"></label>
                <label>计划预算（元）<input type="number" name="budget" min="0" max="10000000" step="0.01" required value="{p["budget"]}"></label>
                <label>交通、住宿、餐饮等预计总费用（元）<input type="number" name="extra_cost" min="0" max="10000000" step="0.01" required value="{p["extra_cost"]}"></label>
                <label class="wide">备注<textarea name="notes" maxlength="500" rows="4">{e(p["notes"])}</textarea></label></div>
                <div class="form-actions"><a class="button button-outline" href="/plans/{p["id"]}">取消</a><button class="button button-primary">保存修改</button></div></form>'''
                return self.send(page("编辑行程",form))
            if path.startswith("/plans/") and path.count("/")==2:
                pid=path.split("/")[2]; p=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone()
                if not p: return self.not_found()
                mode=p["route_mode"] if p["route_mode"] in {"walk","car","transit"} else "transit"
                origin={"longitude":p["origin_longitude"],"latitude":p["origin_latitude"]} if p["origin_longitude"] is not None and p["origin_latitude"] is not None else None
                stops=read_stops(c,pid); timeline,total_km=schedule_stops(stops,mode,p["start_time"],origin); totals=c.execute("SELECT COALESCE(SUM(a.ticket),0) tickets,COALESCE(SUM(a.visit_hours),0) hours FROM plan_items pi JOIN attractions a ON a.id=pi.attraction_id WHERE pi.plan_id=?",(pid,)).fetchone()
                cards=''.join(f'<article class="timeline-item"><span class="timeline-number">{i:02}</span><div class="timeline-content"><div><span class="eyebrow">第 {timeline[i-1]["day"]} 天 · {timeline[i-1]["arrival"]}—{timeline[i-1]["finish"]} · {e(a["category"])} · 游览 {a["visit_hours"]} 小时</span><h3>{e(a["name"])}</h3><p>{e(a["description"])}</p><small>前往本景点预留约 {timeline[i-1]["travel_minutes"]} 分钟</small></div><div class="timeline-actions"><strong>{money(a["ticket"])}</strong><a class="nav-card-link" href="/navigate?id={a["id"]}">导航到这里</a></div></div></article>' for i,a in enumerate(stops,1)) or '<div class="empty-card"><div><strong>还没有安排景点</strong><p>从景点库加入地点后，系统会自动排序并安排每日时间。</p></div><a class="button button-primary" href="/attractions">浏览景点库</a></div>'
                mode_label={"walk":"步行","car":"驾车","transit":"公共交通"}[mode]
                notice=e(q.get("message",[""])[0])
                origin_label="已使用本次获取并保存在本机行程中的起点" if origin else "尚未设置出发位置，将从当前排序首个景点开始计算"
                plan_scripts='<script defer src="/static/planning.js"></script>'
                detail=f'''{f'<div class="flash flash-success">{notice}</div>' if notice else ''}<section class="detail-hero"><div><a class="back-link" href="/plans">← 我的行程</a><span class="eyebrow">YOUR ITINERARY</span><h1>{e(p["title"])}</h1><p>⌖ {e(p["city"])}　·　{e(p["travel_date"])}　·　开始 {e(p["start_time"])}</p></div><div class="detail-budget"><small>计划预算</small><strong>{money(p["budget"])}</strong></div></section><div class="detail-summary"><div><span>景点数量</span><strong>{len(stops)} <small>个</small></strong></div><div><span>门票合计</span><strong>{money(totals["tickets"])}</strong></div><div><span>预计游览</span><strong>{totals["hours"]} <small>小时</small></strong></div><div><span>路线估算 · {mode_label}</span><strong>{total_km} <small>公里</small></strong></div></div><section class="route-estimate"><div><strong>按出发位置、开始时间和景点坐标规划路线</strong><p>{origin_label}。起点已按所选交通方式计算到首站的距离与时间；排程包含建议游览时长、午休和路段预留。此为估算，实时道路与交通耗时请使用地图导航。</p><form method="post" action="/plans/{p["id"]}/replan" class="route-plan-form" id="route-plan-form"><label>计划开始时间<input type="time" name="start_time" value="{e(p["start_time"])}" required></label><label>出行方式<select name="mode"><option value="walk" {"selected" if mode=="walk" else ""}>步行</option><option value="car" {"selected" if mode=="car" else ""}>驾车</option><option value="transit" {"selected" if mode=="transit" else ""}>公共交通</option></select></label><input type="hidden" name="origin_longitude" id="origin-longitude"><input type="hidden" name="origin_latitude" id="origin-latitude"><button class="button button-primary" type="button" id="locate-plan-start">获取当前位置并规划</button><button class="button button-outline" type="submit" name="use_saved" value="1">仅更新时间/方式</button>{'<button class="button button-outline" type="submit" name="clear_origin" value="1">清除已保存起点</button>' if origin else ''}<span id="plan-location-status" role="status"></span></form></div></section><section class="section-heading detail-stops-heading"><div><span class="eyebrow">STOPS IN YOUR TRIP</span><h2>自动规划的每日路线</h2></div><div class="detail-actions"><a class="button button-outline" href="/attractions">＋ 从景点库加景点</a><form method="post" action="/plans/{p["id"]}/delete" data-confirm="确定删除这条行程吗？"><button class="button button-outline button-danger">删除行程</button></form></div></section><div class="timeline">{cards}</div><section class="guide-notes"><h2>出行攻略</h2><p>{e(p["notes"]) or '提前查看景点开放时间和预约要求，按实际交通情况调整顺序。'}</p><p>如果获取了当前位置，系统以当前位置作为路线起点，先按距离选择下一处景点，再尝试缩短总路线；否则从原有首站开始。时间从计划开始时刻计算，12:00—13:00 留作午休，超出当天安排窗口的景点排到下一天。坐标缺失时保留现有顺序。距离使用直线距离和城区道路系数估算，不能替代实时导航。</p><p>位置仅在用户主动点击授权后获取，并保存在本机 SQLite 行程记录中以便刷新后保持排序；可随时点击“清除已保存起点”。建议出发前再次核对官方开放时间、预约政策、天气和交通信息。</p></section>'''
                controls=''.join(f'''<div class="stop-manage"><strong>{e(a["name"])}</strong><div>
                    <form method="post" action="/plans/{p["id"]}/stops"><input type="hidden" name="attraction_id" value="{a["id"]}"><button name="action" value="up" {"disabled" if i==0 else ""}>上移</button><button name="action" value="down" {"disabled" if i==len(stops)-1 else ""}>下移</button>
                    <button name="action" value="remove" class="link-danger" data-confirm="从此行程移除该景点？">移除</button></form></div></div>''' for i,a in enumerate(stops))
                remaining=p["budget"]-totals["tickets"]-p["extra_cost"]
                budget_info=f'''<section class="soft-panel budget-panel"><h2>费用预算</h2>
                    <p>门票 {money(totals["tickets"])} ＋ 其他预计费用 {money(p["extra_cost"])} ＝ 预计总支出 {money(totals["tickets"]+p["extra_cost"])}</p>
                    <p class="{'budget-over' if remaining<0 else ''}">{'超出预算' if remaining<0 else '剩余预算'} {money(abs(remaining))}</p>
                    <a class="button button-outline" href="/plans/{p["id"]}/edit">编辑行程与预算</a></section>'''
                export_links=f'<section class="soft-panel budget-panel no-print"><h2>导出行程</h2><div class="detail-actions"><a class="button button-outline" href="/plans/{p["id"]}/export">下载 CSV</a><button type="button" class="button button-outline" data-print>打印 / 保存 PDF</button></div></section>'
                management=f'''<section class="soft-panel budget-panel"><h2>调整景点顺序</h2><p>手动调整后保存在本机。再次自动规划或加入景点会重新排序。</p>{controls or '<p>暂无景点。</p>'}</section>'''
                detail=detail.replace('<section class="route-estimate">',budget_info+export_links+route_diagram(stops)+'<section class="route-estimate">',1)
                detail=detail.replace('<section class="guide-notes">',management+'<section class="guide-notes">',1)
                return self.send(page(p["title"],detail,extra_scripts=plan_scripts))
            if path == "/analytics":
                city=c.execute("SELECT city,COUNT(*) total,ROUND(AVG(ticket),1) avg_ticket FROM attractions GROUP BY city ORDER BY total DESC,city").fetchall(); cat=c.execute("SELECT category,COUNT(*) total FROM attractions GROUP BY category ORDER BY total DESC,category").fetchall(); month=c.execute("SELECT substr(travel_date,1,7) month,COUNT(*) total FROM plans GROUP BY month ORDER BY month DESC LIMIT 6").fetchall()
                cr=''.join(f'<div class="bar-row"><div><strong>{e(x["city"])}</strong><span>{x["total"]} 个 · 均价 {money(x["avg_ticket"])}</span></div><div class="bar-track"><i style="width:{min(x["total"]*18,100)}%"></i></div></div>' for x in city) or '<p class="muted">暂无数据。</p>'
                gr=''.join(f'<div class="category-row"><span class="category-swatch swatch-{i%5}"></span><strong>{e(x["category"])}</strong><span class="category-track"><i style="width:{min(x["total"]*18,100)}%"></i></span><b>{x["total"]}</b></div>' for i,x in enumerate(cat)) or '<p class="muted">暂无数据。</p>'
                mr=''.join(f'<div class="month-row"><span>{e(x["month"])}</span><div class="bar-track"><i style="width:{min(x["total"]*20,100)}%"></i></div><strong>{x["total"]} 条行程</strong></div>' for x in month) or '<p class="muted">保存行程后，将按月份汇总。</p>'
                return self.send(page("数据分析",f'<section class="page-heading"><div><span class="eyebrow">TRIP INSIGHTS</span><h1>数据分析</h1><p>从城市、类别与出行月份观察你的旅行计划。</p></div></section><div class="analytics-grid"><section class="soft-panel"><div class="panel-title"><div><span class="eyebrow">BY DESTINATION</span><h2>城市景点统计</h2></div></div>{cr}</section><section class="soft-panel"><div class="panel-title"><div><span class="eyebrow">BY CATEGORY</span><h2>景点类别分布</h2></div></div>{gr}</section><section class="soft-panel wide-panel"><div class="panel-title"><div><span class="eyebrow">TRAVEL CALENDAR</span><h2>出行计划月份</h2></div></div>{mr}</section></div>'))
        return self.not_found()

    def attraction_form(self,item=None,error=""):
        def value(k,d=""): return e(item[k] if item else d)
        current_image=value('image_url')
        preview=f'<div class="wide current-image"><span>当前景点图片</span><img src="{current_image}" alt="当前景点图片预览"></div>' if item and item["image_url"] else ''
        return f'''<section class="page-heading"><div><span class="eyebrow">PLACE DETAILS</span><h1>{'编辑景点' if item else '添加景点'}</h1><p>补充景点信息，方便规划路线和估算费用。</p></div><a class="text-link" href="/attractions">← 返回景点库</a></section>{f'<div class="flash flash-error">{e(error)}</div>' if error else ''}<form class="form-card" method="post" enctype="multipart/form-data"><div class="form-grid"><label>景点名称 <em>*</em><input name="name" required maxlength="60" value="{value('name')}" placeholder="例如：黄鹤楼"></label><label>所在城市 <em>*</em><input name="city" required maxlength="40" value="{value('city')}" placeholder="例如：武汉"></label><label>景点类别<input name="category" maxlength="30" value="{value('category','其他')}"></label><label>门票价格（元）<input type="number" name="ticket" min="0" max="100000" step="0.01" value="{value('ticket','0')}"></label><label>建议游览时长（小时）<input type="number" name="visit_hours" min="0.1" max="24" step="0.1" value="{value('visit_hours','2')}"></label><label>经度（高德 GCJ-02）<input type="number" name="longitude" min="-180" max="180" step="0.000001" value="{value('longitude')}" placeholder="例如 114.307600"></label><label>纬度（高德 GCJ-02）<input type="number" name="latitude" min="-90" max="90" step="0.000001" value="{value('latitude')}" placeholder="例如 30.544500"></label><p class="wide nav-coordinate-help">导航坐标可从<a href="https://lbs.amap.com/tools/picker" target="_blank" rel="noopener">高德坐标拾取器</a>获取；经度在前、纬度在后。</p>{preview}<label class="wide">上传景点图片<input type="file" name="image" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"><small>支持 JPG、PNG、WebP，单张不超过 3 MB；不选新图片则保留当前图片。</small></label><label>每日开放时间（选填）<input type="time" name="opens_at" value="{value('opens_at')}"></label><label>每日闭馆时间（选填）<input type="time" name="closes_at" value="{value('closes_at')}"></label><p class="wide">开放时间需同时填写。节假日和每周闭馆安排请另行核实。</p><label class="wide">景点介绍<textarea name="description" maxlength="500" rows="4">{value('description')}</textarea></label></div><div class="form-actions"><a class="button button-outline" href="/attractions">取消</a><button class="button button-primary">保存景点</button></div></form>'''

    def do_POST(self):
        path=urlparse(self.path).path
        if path=="/attractions/import": return self.import_csv()
        try:
            if self.headers.get("Content-Type","").lower().startswith("multipart/form-data"):
                f,uploads=self.multipart_fields()
            else:
                f,uploads=self.fields(),{}
        except ValueError as ex:
            return self.send(page("表单无效",f'<div class="not-found"><h1>无法读取表单</h1><p>{e(ex)}</p><a href="/attractions">返回景点库</a></div>'),400)
        with db() as c:
            match=re.fullmatch(r"/plans/(\d+)/(edit|stops)",path)
            if match:
                pid=int(match.group(1)); operation=match.group(2)
                plan=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone()
                if not plan: return self.not_found()
                if operation=="edit":
                    title=self.val(f,"title"); travel=self.val(f,"travel_date"); notes=self.val(f,"notes")
                    try:
                        date.fromisoformat(travel)
                        budget=float(self.val(f,"budget")); extra=float(self.val(f,"extra_cost","0"))
                        valid=1<=len(title)<=80 and len(notes)<=500 and 0<=budget<=10_000_000 and 0<=extra<=10_000_000
                    except (ValueError,TypeError): valid=False
                    if not valid: return self.send(page("修改失败",f'<div class="not-found"><h1>行程信息无效</h1><p>请检查日期、名称和费用。</p><a href="/plans/{pid}/edit">返回编辑</a></div>'),400)
                    c.execute("UPDATE plans SET title=?,travel_date=?,budget=?,extra_cost=?,notes=? WHERE id=?",(title,travel,budget,extra,notes,pid))
                    return self.redirect(f"/plans/{pid}?message="+quote("行程信息已保存。"))
                action=self.val(f,"action"); aid=self.val(f,"attraction_id")
                ids=[a["id"] for a in read_stops(c,pid)]
                if action not in {"up","down","remove"} or not aid.isdigit() or int(aid) not in ids:
                    return self.send("Invalid stop",400,"text/plain; charset=utf-8")
                index=ids.index(int(aid))
                if action=="remove":
                    ids.pop(index)
                    c.execute("DELETE FROM plan_items WHERE plan_id=? AND attraction_id=?",(pid,int(aid)))
                else:
                    target=index+(-1 if action=="up" else 1)
                    if not 0<=target<len(ids): return self.send("Invalid position",400,"text/plain; charset=utf-8")
                    ids[index],ids[target]=ids[target],ids[index]
                c.executemany("UPDATE plan_items SET sort_order=? WHERE plan_id=? AND attraction_id=?",[(i,pid,a) for i,a in enumerate(ids)])
                return self.redirect(f"/plans/{pid}?message="+quote("景点安排已更新。"))
            if path.startswith("/plans/") and path.endswith("/replan"):
                parts=path.strip("/").split("/")
                try: pid=int(parts[1])
                except (ValueError,IndexError): return self.not_found()
                plan=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone()
                if not plan: return self.not_found()
                start=self.val(f,"start_time","09:00"); mode=self.val(f,"mode","transit")
                if mode not in {"walk","car","transit"}: mode="transit"
                try:
                    hh,mm=(int(x) for x in start.split(":"))
                    if len(start)!=5 or not (0<=hh<=23 and 0<=mm<=59): raise ValueError
                except (ValueError,AttributeError): return self.send(page("行程规划",'<div class="not-found"><h1>开始时间无效</h1><p>请使用有效的 24 小时制时间。</p></div>'),400)
                if "clear_origin" in f:
                    c.execute("UPDATE plans SET start_time=?,origin_longitude=NULL,origin_latitude=NULL WHERE id=?",(start,pid)); origin=None
                elif "use_saved" in f:
                    c.execute("UPDATE plans SET start_time=? WHERE id=?",(start,pid))
                    origin={"longitude":plan["origin_longitude"],"latitude":plan["origin_latitude"]} if plan["origin_longitude"] is not None else None
                else:
                    try: lon=float(self.val(f,"origin_longitude")); lat=float(self.val(f,"origin_latitude"))
                    except ValueError: return self.send(page("行程规划",'<div class="not-found"><h1>没有获取到当前位置</h1><p>请允许浏览器使用位置信息后重试。</p></div>'),400)
                    if not (-180<=lon<=180 and -90<=lat<=90): return self.send("Invalid coordinates",400,"text/plain; charset=utf-8")
                    c.execute("UPDATE plans SET start_time=?,origin_longitude=?,origin_latitude=? WHERE id=?",(start,lon,lat,pid)); origin={"longitude":lon,"latitude":lat}
                c.execute("UPDATE plans SET route_mode=? WHERE id=?",(mode,pid))
                optimize_stops(c,pid,origin)
                return self.redirect(f"/plans/{pid}?mode={mode}&message="+quote("已根据出发位置和计划时间更新路线。"))
            if path=="/attractions/new" or (path.startswith("/attractions/") and path.endswith("/edit")):
                edit=path!="/attractions/new"; aid=path.split("/")[2] if edit else None; name=self.val(f,"name"); city=self.val(f,"city"); category=self.val(f,"category") or "其他"; desc=self.val(f,"description")[:500]
                try:
                    ticket=float(self.val(f,"ticket","0")); hours=float(self.val(f,"visit_hours","2"))
                    longitude=float(self.val(f,"longitude")) if self.val(f,"longitude") else None
                    latitude=float(self.val(f,"latitude")) if self.val(f,"latitude") else None
                except ValueError: return self.send(page("景点信息",self.attraction_form(c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone() if edit else None,"门票和游览时长必须是数字。")),400)
                error=""
                opens=self.val(f,"opens_at"); closes=self.val(f,"closes_at")
                if bool(opens)!=bool(closes) or (opens and (not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",opens) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",closes) or opens>=closes)):
                    error="请同时填写有效的开放和闭馆时间，且开放时间早于闭馆时间。"
                if not 1<=len(name)<=60 or not 1<=len(city)<=40: error="景点名称或城市长度不符合要求。"
                elif not 0<=ticket<=100000 or not 0<hours<=24: error="门票需为非负数，游览时长需在 0 到 24 小时之间。"
                elif (longitude is None) != (latitude is None): error="经度和纬度请同时填写，或同时留空。"
                elif longitude is not None and not (-180<=longitude<=180 and -90<=latitude<=90): error="经纬度超出有效范围。"
                if error: return self.send(page("景点信息",self.attraction_form(c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone() if edit else None,error)),400)
                image_url=c.execute("SELECT image_url FROM attractions WHERE id=?",(aid,)).fetchone()[0] if edit else ""
                if "image" in uploads:
                    try: image_url=self.store_image(uploads["image"])
                    except ValueError as ex: return self.send(page("景点信息",self.attraction_form(c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone() if edit else None,str(ex))),400)
                try:
                    if edit: c.execute("UPDATE attractions SET name=?,city=?,category=?,ticket=?,visit_hours=?,description=?,image_url=?,longitude=?,latitude=? WHERE id=?",(name,city,category[:30],ticket,hours,desc,image_url,longitude,latitude,aid))
                    else: aid=c.execute("INSERT INTO attractions(name,city,category,ticket,visit_hours,description,image_url,longitude,latitude) VALUES(?,?,?,?,?,?,?,?,?)",(name,city,category[:30],ticket,hours,desc,image_url,longitude,latitude)).lastrowid
                    c.execute("UPDATE attractions SET opens_at=?,closes_at=? WHERE id=?",(opens,closes,aid))
                except sqlite3.IntegrityError: return self.send(page("景点信息",self.attraction_form(c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone() if edit else None,"名称已存在，请换一个名称。")),400)
                return self.redirect("/attractions?message="+quote("景点信息已保存。"))
            if path=="/plans/add-attractions":
                ids=list(dict.fromkeys(int(x) for x in f.get("attraction_ids",[]) if x.isdigit()))
                if not ids or len(ids)>100: return self.send(page("批量加入行程",'<div class="not-found"><h1>请选择景点</h1><p>一次可选择 1 至 100 个景点。</p><a href="/attractions">返回景点库</a></div>'),400)
                rows=c.execute(f"SELECT * FROM attractions WHERE id IN ({','.join('?' for _ in ids)})",ids).fetchall()
                if len(rows)!=len(ids): return self.send("Invalid attractions",400,"text/plain; charset=utf-8")
                by_id={row["id"]:row for row in rows}; selected=[by_id[x] for x in ids]
                cities={row["city"] for row in selected}
                if len(cities)!=1: return self.send(page("批量加入行程",'<div class="not-found"><h1>请按城市分批规划</h1><p>每条行程只能安排同一城市的景点。</p><a href="/attractions">返回景点库</a></div>'),400)
                city=next(iter(cities)); mode=self.val(f,"mode","new"); start=self.val(f,"start_time","09:00"); route_mode=self.val(f,"route_mode","transit")
                if route_mode not in {"walk","car","transit"}: route_mode="transit"
                try: hh,mm=(int(x) for x in start.split(":")); valid_time=len(start)==5 and 0<=hh<=23 and 0<=mm<=59
                except (ValueError,TypeError): valid_time=False
                if not valid_time: return self.send("Invalid start time",400,"text/plain; charset=utf-8")
                lon_text=self.val(f,"origin_longitude"); lat_text=self.val(f,"origin_latitude")
                if bool(lon_text)!=bool(lat_text): return self.send("Incomplete origin",400,"text/plain; charset=utf-8")
                if lon_text:
                    try: lon=float(lon_text); lat=float(lat_text)
                    except ValueError: return self.send("Invalid coordinates",400,"text/plain; charset=utf-8")
                    if not (-180<=lon<=180 and -90<=lat<=90): return self.send("Invalid coordinates",400,"text/plain; charset=utf-8")
                if mode=="existing":
                    try: pid=int(self.val(f,"plan_id"))
                    except ValueError: return self.send("Invalid itinerary",400,"text/plain; charset=utf-8")
                    plan=c.execute("SELECT * FROM plans WHERE id=? AND city=?",(pid,city)).fetchone()
                    if not plan: return self.send(page("批量加入行程",'<div class="not-found"><h1>行程选择无效</h1><p>请选择与所选景点同城的行程。</p><a href="/attractions">返回景点库</a></div>'),400)
                    c.execute("UPDATE plans SET start_time=? WHERE id=?",(start,pid))
                elif mode=="new":
                    title=self.val(f,"title"); travel=self.val(f,"travel_date")
                    try: budget=float(self.val(f,"budget","0")); valid_date=date.fromisoformat(travel)>=date.today()
                    except (ValueError,TypeError): budget=-1; valid_date=False
                    if not 1<=len(title)<=80 or not valid_date or not 0<=budget<=10_000_000:
                        return self.send(page("批量加入行程",'<div class="not-found"><h1>行程信息无效</h1><p>请检查名称、出行日期和预算。</p><a href="/attractions">返回景点库</a></div>'),400)
                    pid=c.execute("INSERT INTO plans(title,city,travel_date,budget,notes,start_time) VALUES(?,?,?,?,?,?)",(title,city,travel,budget,"从景点库批量加入地点，系统将按起点和坐标重新规划。",start)).lastrowid
                else: return self.send("Invalid operation",400,"text/plain; charset=utf-8")
                if lon_text:
                    c.execute("UPDATE plans SET origin_longitude=?,origin_latitude=? WHERE id=?",(lon,lat,pid))
                c.execute("UPDATE plans SET route_mode=? WHERE id=?",(route_mode,pid))
                added=0
                for attraction in selected:
                    cur=c.execute("INSERT OR IGNORE INTO plan_items(plan_id,attraction_id,sort_order) VALUES(?,?,COALESCE((SELECT MAX(sort_order)+1 FROM plan_items WHERE plan_id=?),0))",(pid,attraction["id"],pid))
                    added+=cur.rowcount
                current=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone(); origin={"longitude":current["origin_longitude"],"latitude":current["origin_latitude"]} if current["origin_longitude"] is not None else None
                optimize_stops(c,pid,origin)
                if added==0: message="所选景点已全部在该行程中，路线已重新规划。"
                else: message=f"已批量加入 {added} 个景点，并按计划时间和出发位置重新规划。"
                return self.redirect(f"/plans/{pid}?mode={route_mode}&message="+quote(message))
            if path=="/plans/add-attraction":
                aid=self.val(f,"attraction_id"); attraction=c.execute("SELECT * FROM attractions WHERE id=?",(aid,)).fetchone()
                if not attraction: return self.not_found()
                if self.val(f,"mode")=="existing":
                    try: pid=int(self.val(f,"plan_id"))
                    except ValueError: return self.send("Invalid itinerary",400,"text/plain; charset=utf-8")
                    plan=c.execute("SELECT * FROM plans WHERE id=? AND city=?",(pid,attraction["city"])).fetchone()
                    if not plan: return self.send(page("加入行程",'<div class="not-found"><h1>行程选择无效</h1><p>请选择该景点所在城市的行程。</p><a href="/attractions">返回景点库</a></div>'),400)
                    start=self.val(f,"start_time",plan["start_time"] or "09:00")
                    try: hh,mm=(int(x) for x in start.split(":")); assert len(start)==5 and 0<=hh<=23 and 0<=mm<=59
                    except (ValueError,AssertionError): return self.send("Invalid start time",400,"text/plain; charset=utf-8")
                    c.execute("UPDATE plans SET start_time=? WHERE id=?",(start,pid))
                elif self.val(f,"mode")=="new":
                    title=self.val(f,"title"); travel=self.val(f,"travel_date")
                    start=self.val(f,"start_time","09:00")
                    try: budget=float(self.val(f,"budget","0")); valid_date=date.fromisoformat(travel)>=date.today()
                    except (ValueError,TypeError): budget=-1; valid_date=False
                    try: hh,mm=(int(x) for x in start.split(":")); valid_time=len(start)==5 and 0<=hh<=23 and 0<=mm<=59
                    except (ValueError,TypeError): valid_time=False
                    if not 1<=len(title)<=80 or not valid_date or not valid_time or not 0<=budget<=10_000_000:
                        return self.send(page("新建行程",'<div class="not-found"><h1>行程信息无效</h1><p>请检查行程名称、出行日期和预算。</p><a href="/attractions">返回景点库</a></div>'),400)
                    pid=c.execute("INSERT INTO plans(title,city,travel_date,budget,notes,start_time) VALUES(?,?,?,?,?,?)",(title,attraction["city"],travel,budget,"从景点库添加地点，系统已按坐标自动排序并生成时间安排。",start)).lastrowid
                else:
                    return self.send("Invalid operation",400,"text/plain; charset=utf-8")
                try:
                    next_order=c.execute("SELECT COALESCE(MAX(sort_order),-1)+1 FROM plan_items WHERE plan_id=?",(pid,)).fetchone()[0]
                    c.execute("INSERT INTO plan_items(plan_id,attraction_id,sort_order) VALUES(?,?,?)",(pid,attraction["id"],next_order))
                except sqlite3.IntegrityError:
                    return self.redirect(f"/plans/{pid}?message="+quote("该景点已在这条行程中。"))
                current=c.execute("SELECT * FROM plans WHERE id=?",(pid,)).fetchone(); origin={"longitude":current["origin_longitude"],"latitude":current["origin_latitude"]} if current["origin_longitude"] is not None else None
                optimize_stops(c,pid,origin)
                return self.redirect(f"/plans/{pid}?message="+quote("景点已加入，路线顺序和每日时间已自动更新。"))
            if path.startswith("/attractions/") and path.endswith("/delete"):
                aid=path.split("/")[2]
                try: c.execute("DELETE FROM attractions WHERE id=?",(aid,))
                except sqlite3.IntegrityError: return self.redirect("/attractions?message="+quote("该景点已加入行程，请先删除相关行程。"))
                return self.redirect("/attractions?message="+quote("景点已删除。"))
            if path=="/plans/new":
                title=self.val(f,"title"); city=self.val(f,"city"); travel=self.val(f,"travel_date"); start=self.val(f,"start_time","09:00"); notes=self.val(f,"notes")[:500]
                try: budget=float(self.val(f,"budget","0"))
                except ValueError: budget=-1
                try: valid_date=bool(date.fromisoformat(travel)) and date.fromisoformat(travel)>=date.today()
                except ValueError: valid_date=False
                try: hh,mm=(int(x) for x in start.split(":")); valid_time=len(start)==5 and 0<=hh<=23 and 0<=mm<=59
                except ValueError: valid_time=False
                ids=list(dict.fromkeys(int(i) for i in f.get("attractions",[]) if i.isdigit()))
                if not title or len(title)>80 or not city or not valid_date or not valid_time or not 0<=budget<=10000000:
                    return self.send(page("新建行程",'<div class="not-found"><h1>行程信息无效</h1><p>请检查名称、未来日期和非负预算后重试。</p><a class="button button-primary" href="/plans/new">返回表单</a></div>'),400)
                valid=c.execute(f"SELECT id FROM attractions WHERE city=? AND id IN ({','.join('?' for _ in ids)})",[city,*ids]).fetchall() if ids else []
                if len(valid)!=len(ids): return self.send(page("新建行程",'<div class="not-found"><h1>景点选择无效</h1><p>所选景点必须属于目的地城市。</p><a class="button button-primary" href="/plans/new">返回表单</a></div>'),400)
                cur=c.execute("INSERT INTO plans(title,city,travel_date,budget,notes,start_time) VALUES(?,?,?,?,?,?)",(title,city,travel,budget,notes,start)); pid=cur.lastrowid
                c.executemany("INSERT INTO plan_items(plan_id,attraction_id,sort_order) VALUES(?,?,?)",[(pid,i,n) for n,i in enumerate(ids)])
                optimize_stops(c,pid)
                return self.redirect(f"/plans/{pid}")
            if path.startswith("/plans/") and path.endswith("/delete"):
                pid=path.split("/")[2]; c.execute("DELETE FROM plans WHERE id=?",(pid,)); return self.redirect("/plans")
        return self.send("Method not allowed",405,"text/plain; charset=utf-8")

    def import_csv(self):
        length=int(self.headers.get("Content-Length","0") or 0)
        if length<=0 or length>1_000_000: return self.send(page("导入失败",'<div class="not-found"><h1>文件大小无效</h1><p>请选择小于 1 MB 的 CSV 文件。</p><a href="/attractions/import">返回</a></div>'),400)
        raw=self.rfile.read(length)
        boundary=self.headers.get("Content-Type","").split("boundary=")[-1].strip('"')
        if not boundary: return self.send("Expected multipart form",400,"text/plain")
        parts=raw.split(("--"+boundary).encode())
        filepart=next((p for p in parts if b"name=\"file\"" in p),None)
        if not filepart: return self.send("Missing CSV file",400,"text/plain")
        header,sep,payload=filepart.partition(b"\r\n\r\n")
        if not sep: return self.send("Invalid multipart upload",400,"text/plain")
        payload=payload.rsplit(b"\r\n",1)[0]
        filename=""
        for line in header.decode("utf-8","replace").split("\r\n"):
            if line.lower().startswith("content-disposition:"):
                import re
                m=re.search(r'filename="([^"]*)"',line)
                if m: filename=Path(m.group(1)).name.lower()
        try:
            if filename.endswith(".xlsx"):
                headers,rows_dict=parse_xlsx(payload)
            else:
                text=payload.decode("utf-8-sig")
                reader=csv.DictReader(io.StringIO(text)); headers=reader.fieldnames or []
                rows_dict=list(reader)
            required={"name","city"}
            if not headers or not required.issubset({x.strip() for x in headers}): raise ValueError("表格必须包含 name、city 列。")
            rows=[]
            for n,row in enumerate(rows_dict,2):
                row={str(k).strip(): (v or "").strip() for k,v in row.items() if k}
                name,city=row.get("name",""),row.get("city","")
                ticket=float(row.get("ticket") or 0); hours=float(row.get("visit_hours") or 2)
                if not name or len(name)>60 or not city or len(city)>40 or not 0<=ticket<=100000 or not 0<hours<=24:
                    raise ValueError(f"第 {n} 行字段无效。")
                longitude=float(row.get("longitude")) if row.get("longitude") else None
                latitude=float(row.get("latitude")) if row.get("latitude") else None
                if (longitude is None) != (latitude is None) or (longitude is not None and not (-180<=longitude<=180 and -90<=latitude<=90)):
                    raise ValueError(f"第 {n} 行经纬度无效；请同时填写 GCJ-02 经度和纬度。")
                rows.append((name,city,(row.get("category") or "其他")[:30],ticket,hours,(row.get("description") or "")[:500],(row.get("image_url") or "")[:200],longitude,latitude))
                if len(rows)>5000: raise ValueError("单次最多导入 5000 条记录。")
            if not rows: raise ValueError("文件中没有可导入的数据行。")
        except (UnicodeDecodeError,csv.Error,ValueError) as ex:
            return self.send(page("导入失败",f'<div class="not-found"><h1>CSV 校验失败</h1><p>{e(ex)}</p><a class="button button-primary" href="/attractions/import">返回重新选择</a></div>'),400)
        with db() as c:
            before=c.total_changes
            c.executemany("INSERT OR IGNORE INTO attractions(name,city,category,ticket,visit_hours,description,image_url,longitude,latitude) VALUES(?,?,?,?,?,?,?,?,?)",rows)
            inserted=c.total_changes-before
        return self.redirect("/attractions?message="+quote(f"导入完成：新增 {inserted} 条，重复跳过 {len(rows)-inserted} 条。"))

    def do_PUT(self): self.send("Method not allowed",405,"text/plain; charset=utf-8")
    def do_DELETE(self): self.send("Method not allowed",405,"text/plain; charset=utf-8")

    def not_found(self):
        return self.send(page("页面不存在",'<div class="not-found"><span>404</span><h1>这个页面暂时找不到</h1><p>可能对应的记录已被删除。</p><a class="button button-primary" href="/">回到首页</a></div>'),404)


if __name__ == "__main__":
    init_db()
    host="127.0.0.1"; port=int(os.environ.get("PORT","5000"))
    print(f"轻行程已启动：http://{host}:{port}（按 Ctrl+C 停止）")
    ThreadingHTTPServer((host,port),Handler).serve_forever()

