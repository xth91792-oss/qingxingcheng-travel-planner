"""Generate the course report DOCX and UML figures using the bundled python-docx/Pillow."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/'docs'; FIG=DOCS/'report_figures'; FIG.mkdir(parents=True,exist_ok=True); SCREENSHOTS=DOCS/'screenshots'
OUT=ROOT/'旅游路线规划系统专业方向综合实践报告.docx'
FONT_PATH='C:/Windows/Fonts/msyh.ttc'
GREEN='214F45'; PALE='EAF1E9'; GRAY='65756C'; LINE='D9E2DA'; WHITE='FFFFFF'

def font(sz,bold=False):
    try: return ImageFont.truetype(FONT_PATH,sz,index=0)
    except OSError: return ImageFont.load_default()

def draw_box(draw,xy,text,fill='#EAF1E9',outline='#5E8570',fs=22):
    draw.rounded_rectangle(xy,radius=16,fill=fill,outline=outline,width=3)
    x1,y1,x2,y2=xy; f=font(fs); lines=text.split('\n'); heights=[draw.textbbox((0,0),t,font=f)[3] for t in lines]
    y=(y1+y2-sum(heights)-8*(len(lines)-1))/2
    for line,h in zip(lines,heights):
        b=draw.textbbox((0,0),line,font=f); draw.text(((x1+x2-(b[2]-b[0]))/2,y),line,font=f,fill='#203A32'); y+=h+8

def arrow(draw,start,end,color='#537763',width=4):
    draw.line([start,end],fill=color,width=width)
    import math
    a=math.atan2(end[1]-start[1],end[0]-start[0]); L=13
    p1=(end[0]-L*math.cos(a-.5),end[1]-L*math.sin(a-.5)); p2=(end[0]-L*math.cos(a+.5),end[1]-L*math.sin(a+.5))
    draw.polygon([end,p1,p2],fill=color)

def save_arch():
    im=Image.new('RGB',(1500,420),'white'); d=ImageDraw.Draw(im)
    labels=['用户浏览器\n提交表单/查询','Python HTTP\n路由与校验','SQLite\n关系数据存储','HTML 呈现\n转义后响应']
    xs=[30,405,780,1155]
    for x,t in zip(xs,labels): draw_box(d,(x,140,x+300,270),t,fs=23)
    for x in [330,705,1080]: arrow(d,(x,205),(x+65,205))
    d.text((30,35),'系统架构与请求数据流',font=font(28,True),fill='#214F45')
    p=FIG/'architecture.png'; im.save(p); return p

def save_class():
    im=Image.new('RGB',(1500,550),'white'); d=ImageDraw.Draw(im)
    boxes=[(55,145,430,430,'Attraction 景点\n\nPK id\nname, city, category\nticket, visit_hours, image_url\nlongitude, latitude (GCJ-02)'),(560,145,930,430,'PlanItem 行程明细\n\nFK plan_id\nFK attraction_id\nsort_order'),(1065,145,1440,430,'Plan 行程\n\nPK id\ntitle, city, travel_date\nbudget, notes')]
    for x1,y1,x2,y2,t in boxes:
        d.rounded_rectangle((x1,y1,x2,y2),radius=10,fill='#F7F9F5',outline='#678875',width=3)
        lines=t.split('\n'); y=y1+20
        for n,line in enumerate(lines):
            d.text((x1+18,y),line,font=font(20, n==0),fill='#214F45' if n==0 else '#263B33'); y+=30
    arrow(d,(430,280),(560,280)); arrow(d,(1065,280),(930,280))
    d.text((445,245),'1 : 0..*',font=font(18),fill='#537763'); d.text((930,245),'1 : 0..*',font=font(18),fill='#537763')
    d.text((55,35),'静态模型：行程与景点通过中间表建立多对多关系',font=font(27,True),fill='#214F45')
    p=FIG/'class_model.png'; im.save(p); return p

def save_sequence():
    im=Image.new('RGB',(1500,760),'white'); d=ImageDraw.Draw(im)
    xs=[160,545,945,1325]; names=['用户','浏览器','HTTP 应用','SQLite']
    for x,n in zip(xs,names): draw_box(d,(x-110,55,x+110,125),n,fs=21)
    for x in xs: d.line((x,125,x,680),fill='#B8C5BB',width=2)
    msgs=[(160,545,'① 提交行程表单'),(545,945,'② POST /plans/new'),(945,1325,'③ 参数化查询景点'),(1325,945,'④ 返回同城景点'),(945,1325,'⑤ 写入 plans / plan_items'),(945,545,'⑥ 303 跳转详情'),(545,160,'⑦ 展示费用与攻略')]
    yy=190
    for a,b,label in msgs:
        arrow(d,(a,yy),(b,yy)); d.text((min(a,b)+12,yy-28),label,font=font(17),fill='#304A3E'); yy+=67
    d.text((45,15),'动态模型：创建行程顺序图',font=font(27,True),fill='#214F45')
    p=FIG/'sequence.png'; im.save(p); return p

def save_activity():
    im=Image.new('RGB',(1200,840),'white'); d=ImageDraw.Draw(im)
    boxes=[(360,65,840,145,'填写行程信息'),(360,210,840,290,'校验日期、预算、城市'),(360,355,840,435,'选择同城景点'),(360,500,840,580,'保存行程与关联记录'),(360,645,840,725,'查看路线、门票和攻略')]
    for b in boxes: draw_box(d,b[:4],b[4],fs=23)
    for y1,y2 in [(145,210),(290,355),(435,500),(580,645)]: arrow(d,(600,y1),(600,y2))
    d.text((50,25),'动态模型：创建行程活动图（输入校验失败时返回表单）',font=font(26,True),fill='#214F45')
    p=FIG/'activity.png'; im.save(p); return p

def save_test_charts():
    # Visualize measured local results; the stress chart uses the previously
    # recorded 1–50 worker sweep, while the route chart uses the actual Locust run.
    im=Image.new('RGB',(1500,620),'white'); d=ImageDraw.Draw(im)
    d.text((55,28),'并发压力测试：响应时间随并发数变化',font=font(30,True),fill='#214F45')
    left,top,right,bottom=120,110,1410,500
    for val in [0,100,200,300,400,500,600]:
        y=bottom-int(val/600*(bottom-top)); d.line((left,y,right,y),fill='#E1E8E2',width=2)
        d.text((45,y-12),str(val),font=font(16),fill='#65756C')
    d.line((left,top,left,bottom),fill='#65756C',width=2); d.line((left,bottom,right,bottom),fill='#65756C',width=2)
    conc=[1,5,10,15,20,25,30,40,50]
    avg=[9.2,5.6,22.4,17.3,24.6,38.8,35.9,41.5,64.5]
    p95=[12.4,12.4,13.6,20.2,21.4,47.4,29.5,27.8,514.6]
    group=(right-left)/len(conc)
    for i,(n,a,p) in enumerate(zip(conc,avg,p95)):
        cx=left+group*(i+.5); bw=26
        for off,value,color in [(-15,a,'#6E9C82'),(15,p,'#D89C66')]:
            y=bottom-int(value/600*(bottom-top)); d.rectangle((cx+off-bw/2,y,cx+off+bw/2,bottom),fill=color)
        lab=str(n); box=d.textbbox((0,0),lab,font=font(16)); d.text((cx-(box[2]-box[0])/2,bottom+12),lab,font=font(16),fill='#304A3E')
    d.text((left,bottom+45),'并发用户数',font=font(17),fill='#65756C')
    d.rectangle((1000,45,1025,68),fill='#6E9C82'); d.text((1035,43),'平均响应时间（ms）',font=font(17),fill='#304A3E')
    d.rectangle((1250,45,1275,68),fill='#D89C66'); d.text((1285,43),'P95（ms）',font=font(17),fill='#304A3E')
    p1=FIG/'stress_test_results.png'; im.save(p1)

    im=Image.new('RGB',(1500,620),'white'); d=ImageDraw.Draw(im)
    d.text((55,28),'Locust 5 用户实测：各页面响应时间',font=font(30,True),fill='#214F45')
    left,top,right,bottom=120,110,1410,500
    for val in [0,5,10,15,20,25,30]:
        y=bottom-int(val/30*(bottom-top)); d.line((left,y,right,y),fill='#E1E8E2',width=2)
        d.text((65,y-12),str(val),font=font(16),fill='#65756C')
    d.line((left,top,left,bottom),fill='#65756C',width=2); d.line((left,bottom,right,bottom),fill='#65756C',width=2)
    names=['数据分析','景点库','行程列表','首页']; avg=[6.57,7.05,6.49,7.97]; p95=[11,15,11,15]
    group=(right-left)/len(names)
    for i,(name,a,p) in enumerate(zip(names,avg,p95)):
        cx=left+group*(i+.5); bw=78
        for off,value,color in [(-45,a,'#6E9C82'),(45,p,'#D89C66')]:
            y=bottom-int(value/30*(bottom-top)); d.rectangle((cx+off-bw/2,y,cx+off+bw/2,bottom),fill=color)
        box=d.textbbox((0,0),name,font=font(18)); d.text((cx-(box[2]-box[0])/2,bottom+12),name,font=font(18),fill='#304A3E')
    d.text((left,bottom+45),'Locust 2.47.0 · 5 用户 · 165 请求 · 0 失败 · 聚合平均 7.18 ms · 聚合 P95 14 ms',font=font(17),fill='#65756C')
    d.rectangle((980,45,1005,68),fill='#6E9C82'); d.text((1015,43),'平均（ms）',font=font(17),fill='#304A3E')
    d.rectangle((1150,45,1175,68),fill='#D89C66'); d.text((1185,43),'P95（ms）',font=font(17),fill='#304A3E')
    p2=FIG/'locust_page_results.png'; im.save(p2)

    im=Image.new('RGB',(1500,620),'white'); d=ImageDraw.Draw(im)
    d.text((55,28),'容量测试：10,013 条数据下查询响应',font=font(30,True),fill='#214F45')
    left,top,right,bottom=120,110,1410,500
    for val in [0,5,10,15,20]:
        y=bottom-int(val/20*(bottom-top)); d.line((left,y,right,y),fill='#E1E8E2',width=2)
        d.text((65,y-12),str(val),font=font(16),fill='#65756C')
    d.line((left,top,left,bottom),fill='#65756C',width=2); d.line((left,bottom,right,bottom),fill='#65756C',width=2)
    names=['城市/类别统计','精确关键词搜索']; avg=[13.0,9.6]; p95=[15.4,13.6]; group=(right-left)/len(names)
    for i,(name,a,p) in enumerate(zip(names,avg,p95)):
        cx=left+group*(i+.5); bw=100
        for off,value,color in [(-60,a,'#6E9C82'),(60,p,'#D89C66')]:
            y=bottom-int(value/20*(bottom-top)); d.rectangle((cx+off-bw/2,y,cx+off+bw/2,bottom),fill=color)
        box=d.textbbox((0,0),name,font=font(19)); d.text((cx-(box[2]-box[0])/2,bottom+12),name,font=font(19),fill='#304A3E')
    d.text((left,bottom+48),'10,013 条（13 条示例 + 10,000 条合成记录）· SQLite 约 1.12 MiB · 单并发各 4 次',font=font(17),fill='#65756C')
    d.rectangle((980,45,1005,68),fill='#6E9C82'); d.text((1015,43),'平均响应（ms）',font=font(17),fill='#304A3E')
    d.rectangle((1235,45,1260,68),fill='#D89C66'); d.text((1270,43),'P95（ms）',font=font(17),fill='#304A3E')
    p3=FIG/'capacity_test_results.png'; im.save(p3)
    return p1,p2,p3

def shade(cell,color):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),color); tcPr.append(shd)

def set_cell(cell,text,bold=False,color='263B33',size=9,center=False):
    cell.text=''; cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p=cell.paragraphs[0]; p.paragraph_format.space_after=Pt(2); p.paragraph_format.space_before=Pt(2)
    if center: p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run(str(text)); r.bold=bold; r.font.name='Microsoft YaHei'; r.font.size=Pt(size); r.font.color.rgb=RGBColor.from_string(color); r._element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei')

def table(doc,headers,rows,widths=None,size=8.5):
    t=doc.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'; t.autofit=False
    for j,h in enumerate(headers): shade(t.rows[0].cells[j],GREEN); set_cell(t.rows[0].cells[j],h,True,WHITE,size,True)
    for i,row in enumerate(rows):
        cells=t.add_row().cells
        for j,val in enumerate(row):
            if i%2==1: shade(cells[j],'F4F7F3')
            set_cell(cells[j],val,size=size,center=(j>0 and len(str(val))<24))
    if widths:
        for row in t.rows:
            for j,w in enumerate(widths): row.cells[j].width=Inches(w)
    doc.add_paragraph().paragraph_format.space_after=Pt(2)
    return t

def para(doc,text,style=None,boldlead=None):
    p=doc.add_paragraph(style=style)
    p.paragraph_format.space_after=Pt(6); p.paragraph_format.line_spacing=1.12
    if boldlead and text.startswith(boldlead):
        r=p.add_run(boldlead); r.bold=True; p.add_run(text[len(boldlead):])
    else:p.add_run(text)
    return p

def heading(doc,text,level=1):
    p=doc.add_paragraph(style=f'Heading {level}'); p.add_run(text); return p

def fig(doc,path,caption,width=6.35):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(str(path),width=Inches(width))
    c=doc.add_paragraph(caption); c.alignment=WD_ALIGN_PARAGRAPH.CENTER; c.paragraph_format.space_after=Pt(10)
    for r in c.runs:r.font.size=Pt(9);r.font.color.rgb=RGBColor.from_string(GRAY)

def screenshot(doc,filename,caption,width=6.45):
    path=SCREENSHOTS/filename
    if not path.exists(): raise FileNotFoundError(f'缺少报告截图：{path}')
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(3); p.paragraph_format.space_after=Pt(2); p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(path),width=Inches(width))
    c=doc.add_paragraph(caption); c.alignment=WD_ALIGN_PARAGRAPH.CENTER; c.paragraph_format.space_after=Pt(10)
    for r in c.runs:r.font.size=Pt(9);r.font.color.rgb=RGBColor.from_string(GRAY)

def add_page_field(p):
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run('— '); r.font.size=Pt(9)
    fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); p._p.append(fld)
    p.add_run(' —')

def main():
    arch=save_arch(); cls=save_class(); seq=save_sequence(); act=save_activity(); stress_chart,locust_chart,capacity_chart=save_test_charts()
    doc=Document(); sec=doc.sections[0]
    sec.page_width=Inches(8.5); sec.page_height=Inches(11); sec.top_margin=Inches(.72); sec.bottom_margin=Inches(.72); sec.left_margin=Inches(.78); sec.right_margin=Inches(.78)
    normal=doc.styles['Normal']; normal.font.name='Microsoft YaHei'; normal.font.size=Pt(10.5); normal.font.color.rgb=RGBColor.from_string('283A33'); normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei')
    normal.paragraph_format.space_after=Pt(6); normal.paragraph_format.line_spacing=1.12
    for name,size,col in [('Title',26,GREEN),('Heading 1',17,GREEN),('Heading 2',12,'3D705C'),('Heading 3',10,'3D705C')]:
        st=doc.styles[name];st.font.name='Microsoft YaHei';st.font.size=Pt(size);st.font.bold=(name!='Title');st.font.color.rgb=RGBColor.from_string(col);st._element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei');st.paragraph_format.space_before=Pt(12);st.paragraph_format.space_after=Pt(6)
    header=sec.header.paragraphs[0]; header.text='武汉科技大学　计算机科学与技术学院　·　专业方向综合实践'; header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    for r in header.runs:r.font.size=Pt(8);r.font.color.rgb=RGBColor.from_string('87958C')
    add_page_field(sec.footer.paragraphs[0])

    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(74);r=p.add_run('武汉科技大学\n计算机科学与技术学院');r.bold=True;r.font.name='Microsoft YaHei';r.font.size=Pt(17);r.font.color.rgb=RGBColor.from_string(GREEN);r._element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei')
    p=doc.add_paragraph(style='Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(74);p.add_run('旅游路线规划系统专业方向综合实践报告')
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(10);r=p.add_run('项目名称：轻行程');r.font.size=Pt(14);r.font.color.rgb=RGBColor.from_string('60766A')
    doc.add_paragraph('\n')
    table(doc,['信息项','填写内容'],[['课程名称','专业方向综合实践'],['学生姓名','________________'],['学号','________________'],['班级','________________'],['指导教师','________________'],['完成日期','________________']],widths=[1.6,4.6],size=11)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_before=Pt(28);r=p.add_run('课程设计报告');r.font.size=Pt(11);r.font.color.rgb=RGBColor.from_string(GRAY)
    doc.add_page_break()

    heading(doc,'摘要',1)
    para(doc,'本报告说明“轻行程”旅游路线规划网站的需求分析、系统设计、数据库实现与测试结果。系统支持景点资料维护、路线攻略、城市统计、Excel/CSV 导入、浏览器定位导航，以及从景点库把景点直接加入同城行程并自动优化顺序、估算每日游览时间。新增/编辑景点支持上传 JPG、PNG、WebP 图片。导航由高德地图提供实时路线与预计耗时；本地排程则按坐标、交通方式和建议游览时长进行估算。报告记录 SQL 注入与 XSS 检查、1 万条容量检查、Locust 并发测试，以及新增行程排程和图片上传集成测试。浏览器定位授权及高德地图实际路线展示尚需在真实浏览器确认；旧操作系统和百度/360浏览器组合仍标记为待实测。')
    para(doc,'关键词：旅游路线规划；自动排程；景点图片上传；位置服务；SQLite；Locust')
    heading(doc,'目录',1)
    for x in ['一、系统概述与选题依据','二、需求分析与方案比较','三、系统设计与 UML 建模','四、系统实现与关键技术','五、系统运行与测试结果','5.1 系统运行界面','5.2 功能与测试结果','5.3 兼容性矩阵','5.4 压力测试','5.5 容量测试','5.6 测试记录边界','六、总结与改进方向','附录 A　测试方案与执行记录','附录 B　启动步骤与 Excel 表头','附录 C　图片来源与许可']:
        para(doc,x)

    heading(doc,'一、系统概述与选题依据',1)
    heading(doc,'1.1 课程目标对应',2)
    para(doc,'课程任务书要求综合应用专业知识实现具有实际用途的系统，完成需求分析、UML 建模、实现和测试，并提交设计说明与实践报告。轻行程选取参考范围第 3 项旅游景点/路线规划网站，面向个人出游信息整理场景，不依赖专用硬件或地图 Web 服务密钥；导航路线由用户主动跳转到地图 URI 服务规划。')
    table(doc,['任务书要求','本项目对应内容','报告位置'],[
      ['系统需求与同类比较','需求表、旅游平台/手工表格比较','第二章'],['功能实现与数据库增删改查','景点 CRUD、行程建立与删除、SQLite 关系表','第四章'],['UML 静态/动态模型','用例说明、类图、顺序图、活动图','第三章'],['测试工具与测试结果','Chrome、urllib、Locust 2.47.0；SQLi/XSS 与 1 万条容量检查','第五章'],['统计分析功能','城市、类别与月份聚合','第四、五章'],['测试总结与改进','压力退化点、兼容性限制、批量导入和后续改进','第五、六章']])
    heading(doc,'1.2 系统目标和范围',2)
    para(doc,'系统把“发现景点—按城市选点—安排路线—估算费用—导航出发—阅读攻略”连成完整流程。推荐数据覆盖武汉、北京和上海；景点记录包含名称、城市、类别、票价、游览时长、介绍、照片链接和高德 GCJ-02 经纬度。用户授权浏览器定位后，可从当前地点导航到景点，并在高德地图选择步行、驾车或公交；预计耗时与实时路况以地图页面返回结果为准。网站不自行计算交通时间，也不提供自研的连续语音导航。')

    heading(doc,'二、需求分析与方案比较',1)
    heading(doc,'2.1 功能和质量需求',2)
    table(doc,['编号','需求','验收点'],[
      ['F1','景点维护','新增、查看、编辑、删除；名称/介绍搜索；城市筛选'],['F2','路线规划','创建行程并选择同一城市内多个景点'],['F3','推荐攻略','首页展示城市推荐路线；详情给出顺序、实用提示和预算'],['F4','统计分析','按城市和类别统计景点，按月份统计行程'],['F5','数据导入','读取 .xlsx 首张工作表或 CSV，校验并去重'],['F6','导航','授权浏览器定位；选择步行、驾车、公交并在高德地图查看路线和预计耗时'],['F7','行程自动排程','景点库同城多选批量加入；按授权的当前位置、计划开始时间和交通方式重排景点并生成时间表'],['F8','本地图片上传','上传 JPG、PNG、WebP 景点图，单张限制 3 MB'],['Q1','安全','参数化 SQL、输出转义、数值/文件大小校验、图片签名检查和定位权限'],['Q2','可运行性','Python 3.10+ 和 SQLite；导航使用高德 URI，不需服务端地图密钥'],['Q3','易用性','中文界面、空状态反馈、桌面与窄屏 CSS 布局']])
    heading(doc,'2.2 同类方案比较',2)
    table(doc,['方案','优势','限制','项目取舍'],[
      ['在线旅游/地图平台','地点和导航丰富','联网、账号、API 与功能依赖较多','用本地示例景点演示核心规划流程'],['电子表格人工规划','易用、自由','关联校验和自动汇总较弱','用关系表表达行程—景点并自动统计'],['轻行程','本地可运行、数据可控、范围适合作业','不含实时交通、多用户和地图','聚焦需求闭环，优先完成并验证']])

    heading(doc,'三、系统设计与 UML 建模',1)
    heading(doc,'3.1 技术架构',2)
    para(doc,'系统使用 Python 标准库 http.server 接收请求，路由处理输入校验并通过 SQLite 参数化语句访问数据库；HTML 响应对用户输入进行转义，CSS 负责自适应布局。定位在浏览器端完成，用户选择路线后网站打开高德地图 URI；路线规划和预计耗时由高德地图服务提供。图片由 Wikimedia Commons 文件端点加载。')
    fig(doc,arch,'图 1　系统架构与主要请求数据流')
    heading(doc,'3.2 功能模块与用例',2)
    table(doc,['参与者','用例','基本流程'],[['个人旅行者','维护景点','录入/编辑地点资料，按名称或城市查找，需要时删除未关联记录。'],['个人旅行者','规划旅行','选择城市、日期、预算和景点，保存后查看费用与攻略。'],['个人旅行者','导航到景点','允许浏览器获取当前位置；选择步行、驾车或公交；在高德路线页查看预计耗时。'],['个人旅行者','查看分析','查看目的地分布、类别数量和出行月份统计。'],['管理员/演示者','批量导入','上传 Excel/CSV，系统先校验表头/范围，再事务写入并跳过重复名称。']])
    heading(doc,'3.3 静态模型与数据库',2)
    fig(doc,cls,'图 2　核心实体类图；PlanItem 保存多对多关系及景点顺序')
    table(doc,['表','主要字段','约束与用途'],[
      ['attractions','id、name、city、category、ticket、visit_hours、description、image_url、longitude、latitude','景点主表；名称唯一；门票非负；时长为 (0,24]；坐标列使用 GCJ-02。'],
      ['plans','id、title、city、travel_date、budget、notes','行程主表；保存日期、预算及攻略文字。'],
      ['plan_items','plan_id、attraction_id、sort_order','联合主键防重复；外键级联删除行程明细；保留路线顺序。']])
    para(doc,'主要索引包括景点 city/category、行程 travel_date 和行程明细 (plan_id, sort_order)，支持常用筛选和聚合。启动迁移会为内置景点补齐经纬度；用户可在景点编辑表单或导入表中设置自定义景点坐标。删除仍被行程引用的景点会被 SQLite 外键拒绝，避免留下损坏路线。')
    heading(doc,'3.4 动态模型',2)
    fig(doc,seq,'图 3　创建行程顺序图')
    fig(doc,act,'图 4　创建行程活动图；校验失败不写入数据')

    heading(doc,'四、系统实现与关键技术',1)
    heading(doc,'4.1 主要页面与流程',2)
    table(doc,['页面','实现内容'],[
      ['首页','景点/城市/计划数量概览、北京/上海/武汉推荐路线卡片'],
      ['景点库','真实景点图片、介绍、类别、票价、时长；搜索/城市筛选和 CRUD'],
      ['行程列表/详情','景点顺序、门票合计、估算时长、预算余额、攻略备注'],
      ['导航页','请求浏览器定位，生成步行/驾车/公交高德路线链接，由地图页面显示预计耗时'],
      ['数据分析','城市景点数量与均价、类别分布、按月行程数'],
      ['批量导入','支持 Excel .xlsx 和 UTF-8 CSV；最多 1 MB、5000 行，解压内容上限 12 MB']])
    heading(doc,'4.2 推荐路线与攻略',2)
    table(doc,['城市','推荐计划','预置顺序与攻略概要'],[
      ['北京','经典三日游','故宫—景山；天坛—前门；颐和园；长城另安排整日并提前预约交通。'],
      ['上海','城市漫游两日','豫园—外滩日落夜景；上海博物馆；迪士尼单独安排整天。'],
      ['武汉','山水人文一日','上午省博物馆预约参观；下午东湖；黄鹤楼和户部巷可安排另一天。']])
    para(doc,'攻略、门票和开放政策是演示参考。系统提示用户出发前核对景点官方预约、开放时间、天气与交通信息，不将示例价视为实时票价。')
    heading(doc,'4.3 Excel 导入和输入校验',2)
    para(doc,'XLSX 导入只读取首个工作表中的单元格值，不运行宏或公式。必需列为 name、city；category、ticket、visit_hours、description、image_url、longitude、latitude 为可选列。导航坐标需同时填写 longitude 和 latitude，并采用高德 GCJ-02 坐标系。程序限制上传长度，限制解压后文件总量和 5000 行，校验名称/城市长度、门票范围、游览时长和坐标后写入数据库，重复景点名称使用 INSERT OR IGNORE 跳过。')
    heading(doc,'4.4 安全设计',2)
    table(doc,['威胁/攻击思路','防御措施','本机验证'],[
      ['SQL 注入：搜索框输入\n\' OR 1=1 --，试图改写 WHERE 条件','所有搜索和写入值使用 SQLite ? 参数占位；不拼接用户 SQL','已测：响应不返回全表，也没有其他城市所有记录'],
      ['XSS：景点介绍输入 <script>alert(1)</script>','HTML 输出使用 html.escape；设置 Content-Security-Policy 和 nosniff','已测：返回 &lt;script&gt; 编码文本，不执行标签'],
      ['越界/畸形输入','服务端检查长度、门票、时长、日期、预算和同城景点归属','行程表单和导入路径具备校验；异常输入返回错误'],
      ['大文件/Excel 解压炸弹','请求体最大 1 MB，工作簿解压总量限制 12 MB，最多 5000 行','限制已实现；本次未进行恶意压缩包专项测试'],
      ['跨站请求/未授权变更','删除使用 POST；只绑定 127.0.0.1；设置 CSP','系统没有登录和 CSRF token，仅限本机演示；公网部署前须补齐'],
      ['位置隐私','浏览器仅在用户点击后请求定位；坐标由前端生成路线链接','网站不保存定位轨迹；点击高德路线后，起点坐标会随 URI 发送给高德地图']])
    para(doc,"SQL 注入对比示例：危险写法把搜索词直接拼进 `SELECT * FROM attractions WHERE name LIKE ...` 字符串，会把输入当 SQL 结构；正确写法为 `SELECT * FROM attractions WHERE name LIKE ?` 并绑定查询值。不要在演示中对任何真实网站执行攻击测试。")

    heading(doc,'4.5 当前位置导航与耗时查询',2)
    para(doc,'景点卡片和行程景点项提供“导航”入口。导航页在用户点击“获取当前位置”后调用浏览器 Geolocation API；浏览器显示权限提示，用户拒绝授权时页面提供权限与重试说明。浏览器返回 GPS 坐标后，前端转换为高德路线 URI 所需的 GCJ-02 起点坐标，并与数据库中景点 GCJ-02 坐标组成导航链接。')
    table(doc,['出行方式','高德 URI mode','返回内容'],[
      ['步行','walk','步行路线及地图服务计算的预计用时'],
      ['驾车','car','驾车路线及预计用时；实时路况由地图服务提供'],
      ['公共交通','bus','公交/地铁换乘方案及预计用时']])
    para(doc,'导航功能不伪造固定耗时；用户选择方式后会跳转高德地图路线页查看该时刻的路线和预计耗时，手机上会尝试调起高德地图 App。高德 URI API 支持 PC 与移动端路径规划，并定义 car、bus、walk 三种 mode。行程列表另提供基于坐标与平均速度的离线粗略时间安排，不能替代导航地图的实时 ETA。参考：https://developer.amap.com/api/uri-api/guide/travel/route。')
    para(doc,'内置 13 个景点在数据库中配置了示例 GCJ-02 坐标；坐标可在编辑表单修改，也可通过批量导入的 longitude、latitude 列提供。自定义景点缺少坐标时，导航页提示先编辑坐标。实际定位及路线详情需要设备定位权限和互联网访问。')
    heading(doc,'4.6 景点库加入行程与自动排程',2)
    para(doc,'景点库提供逐个加入和批量选择两种入口。用户先勾选同一城市的多个景点，再选择加入已有行程或新建行程，设置开始时间与交通方式，提交后一次性关联并自动规划。也可在提交批量选择时主动授权当前位置，将浏览器 GPS（WGS-84）转换为 GCJ-02 后作为路线起点；系统按当前位置选择最近首站，再重排其余景点。若未在批量提交时获取位置，可在行程详情重新获取并规划。已授权坐标保存在本机行程数据库中以保持顺序，用户可以清除。坐标缺失时无法用距离优化该组路线。')
    para(doc,'系统结合用户设置的开始时间、建议游览时长、12:00—13:00 午间休息以及步行/驾车/公共交通平均速度估算分日时间线，并把从当前位置到首站的预留距离和时间纳入计算。距离依据是坐标直线距离乘城区道路系数；未接入实时路况或路网寻路，因此只是用于提高行程安排效率的近似方案。各站真实道路路线和 ETA 仍交由高德地图计算。')
    para(doc,'新增或编辑景点时可上传 JPG、PNG 或 WebP 图片，单张不超过 3 MB。服务端检查扩展名和文件头签名，使用随机文件名保存到 static/uploads；编辑景点未选新图时保留原图。')

    heading(doc,'五、系统运行与测试结果',1)
    heading(doc,'5.1 系统运行界面',2)
    para(doc,'截图展示轻行程网站的首页、景点库、图片上传表单、自动排程行程、行程管理和统计分析。更新后的景点库、图片表单和排程详情由 Chrome 实际打开本机站点后采集。Locust 截图展示本机压测控制台及完成后的请求汇总。导航页面通过 HTTP 冒烟检查；真实定位和地图耗时仍待手动验收。')
    screenshot(doc,'屏幕截图 2026-10-26 171758.png','图 5　系统首页：概览指标与北京、上海、武汉推荐路线')
    screenshot(doc,'屏幕截图 2026-10-26 171815.png','图 6　系统首页下部：推荐路线卡片、最近行程与城市分布')
    screenshot(doc,'屏幕截图 2026-10-26 171852.png','图 7　景点库：上海与北京景点照片、介绍及批量导入入口')
    screenshot(doc,'屏幕截图 2026-10-26 171856.png','图 8　行程列表：目的地、日期、景点数量、门票合计与预算')
    screenshot(doc,'屏幕截图 2026-10-26 171901.png','图 9　数据分析：城市景点统计、类别分布与出行月份')
    screenshot(doc,'运行首页.png','图 10　轻行程运行版首页：本机 Chrome 实际运行界面')
    screenshot(doc,'景点批量加入.png','图 11　景点库批量选择：同城多选后可选择行程、开始时间、交通方式和当前位置规划')
    screenshot(doc,'景点图片上传表单.png','图 12　新增景点表单：支持上传 JPG、PNG、WebP 图片')
    screenshot(doc,'当前位置自动排程.png','图 13　行程详情：授权当前位置、设置开始时间和交通方式后重新规划路线')
    heading(doc,'5.2 功能与测试结果',2)
    table(doc,['项目','实际记录'],[
      ['操作系统','Windows 当前开发环境；Win7/Win8/Linux 未安装虚拟测试机'],
      ['运行时','本机 Python 运行环境；项目要求 Python 3.10+'],
      ['Web 服务','Python Flask 开发服务，127.0.0.1:5000'],
      ['数据库','SQLite 本地文件；测试数据库由临时目录生成并在结束后清除'],
      ['浏览器/导航检查','Chrome 实际打开首页；/navigate?id=1 与导航 JS 返回 HTTP 200；真实定位授权和地图耗时未人工确认'],
      ['新增功能集成测试','隔离 SQLite 完成景点库创建行程/加入已有行程、路线排序/时间线和 PNG 图片上传；图片 GET 200、MIME 正确'],
      ['压力测试工具','Locust 2.47.0 Web UI；5 用户，约 30 秒只读浏览，165 请求、0 失败，聚合平均 7.18 ms、P95 14 ms']])
    table(doc,['用例编号','测试操作','预期结果','实际结果'],[
      ['TC-01 功能冒烟','Chrome 打开首页、景点库、行程列表、数据分析','页面可访问且返回成功','首页实测可显示；页面 HTTP 检查通过'],
      ['TC-02 路线导航','打开景点导航页和脚本资源','导航页加载，前端脚本返回成功','两资源 HTTP 200；定位和地图端到端待验收'],
      ['TC-03 SQL 注入','景点搜索提交字符串 ‘ OR 1=1 --','输入作为普通值，不能扩大查询结果','查询语义未改变，未返回全表'],
      ['TC-04 XSS','介绍字段提交 <script>alert(1)</script> 并查看页面','脚本标签转义显示，不执行','响应中标签被转义为文本'],
      ['TC-05 文件导入','上传一行 XLSX 示例并按名称搜索','合法记录写入并可检索','一行 XLSX 导入成功；1 万行文件专项待测'],
      ['TC-06 并发压力','Locust 2.47.0，5 用户、约 30 秒只读访问','记录请求量、延迟分位数和失败率','165 请求；失败 0；平均 7.18 ms；P95 14 ms'],
      ['TC-07 数据容量','临时 SQLite 生成 10,013 条记录，查询统计和关键词','页面可返回且记录延迟、错误数','统计平均 13.0/P95 15.4 ms；搜索平均 9.6/P95 13.6 ms；0 错误'],
      ['TC-08 景点加入与自动排程','隔离 SQLite 中从景点库创建新行程、再加入同城第二个景点，打开行程详情','已有/新行程均可添加，并按坐标重排、生成每日时间线','端到端通过：两站点写入，开始时间和时间线可见'],
      ['TC-09 本地图片上传','通过新增景点表单上传 PNG，再读取保存后的图片 URL','通过格式签名检查，站点返回图片内容和正确 MIME','临时库测试通过：图片 GET 200，Content-Type 为 image/png'],
      ['TC-10 当前位置与开始时间排程','在隔离测试中提交有效起点坐标、开始时间和交通方式','起点坐标保存到本机行程；最近邻从当前位置开始，首站到达时间晚于计划出发时间','接口集成测试通过；真实浏览器定位权限和实机 GPS 精度仍需人工验收'],
      ['TC-11 景点批量加入','在景点库勾选同城多个地点，选择已有/新建行程提交；再尝试混合城市提交','一次添加多条关联并自动排序；混合城市请求拒绝且不生成部分行程','隔离库测试通过：已有行程 3 景点、新建行程 2 景点均成功，按当前位置排首站；混城返回 400 且无部分写入']])
    screenshot(doc,'locust-test-running.png','图 14　Locust 2.47.0 测试运行界面：5 个虚拟用户访问本机网站')
    screenshot(doc,'locust-test-results.png','图 15　Locust 2.47.0 停止后的结果界面：165 请求、0 失败')
    fig(doc,locust_chart,'图 16　Locust 实测各页面响应时间；页面请求 165 次汇总')
    table(doc,['用例','实际结果'],[
      ['首页、景点页、统计页、行程表单','HTTP 200；示例数据可见'],
      ['行程创建及汇总','成功创建两景点路线；门票合计 ¥70，预计游览 5.5 小时'],
      ['北京、上海、武汉推荐路线','三条推荐行程均可在行程列表中访问；修正上海路线避免跨城景点'],
      ['导航页及静态脚本','/navigate?id=1 与 /static/navigation.js 均返回 HTTP 200；脚本由同源提供'],
      ['景点导航入口与坐标迁移','景点页包含导航链接；SQLite 中 13 个内置景点均已有 GCJ-02 坐标'],
      ['导航权限与地图耗时','实现浏览器定位授权和步行/驾车/公交链接；实际浏览器定位、高德路线及预计耗时尚未人工验收'],
      ['XLSX 批量导入','使用一行示例 .xlsx 上传成功；重定向回景点列表并可检索新记录'],
      ['SQL 注入输入','搜索 payload 不改变查询语义，不显示全表结果'],
      ['XSS 输入','景点介绍在 HTML 响应中已转义为文本']])
    heading(doc,'5.3 兼容性测试矩阵',2)
    para(doc,'矩阵把“计划支持条件”和“实机测试状态”分开记录。浏览器版本与系统发行版需要在最终提交前补填；此处没有将未安装的系统/浏览器组合标成通过。项目需要 Python 3.10+，Win7/Win8 不属于本项目承诺的运行目标。')
    matrix=[
      ['Windows 7','不支持/不测','不支持/不测','不支持/不测','Python 3.10+ 运行环境不在本项目目标范围'],
      ['Windows 8','不支持/不测','不支持/不测','不支持/不测','同上；具体版本若另配旧 Python 需另行适配'],
      ['Windows 10','目标支持，待实测','目标支持，待实测','目标支持，待实测','HTTP 服务与浏览器条件符合时预期可用；未实际逐格验证'],
      ['Linux（发行版待填写）','目标支持，待实测','待确认该系统版本','待确认该系统版本','Python 3.10+ 可运行；国产浏览器 Linux 版需确认发行版与可安装性']]
    table(doc,['操作系统','Google Chrome','百度浏览器','360 浏览器','结论/说明'],matrix,size=8)
    para(doc,'实际测试方法：在每个系统安装并记录浏览器版本；访问首页、景点搜索、日期表单、行程详情和统计页；检查 CSS :has、图片、中文字体和表格窄屏布局；记录 HTTP 状态、截图和缺陷。当前真实浏览器逐格结果：待实测。')
    heading(doc,'5.4 压力测试与退化点',2)
    para(doc,'压力测试针对本机默认示例数据库（13 个初始景点/3 条推荐计划），向首页并发访问。每个并发档位由固定数量 worker 同时发请求，记录延迟分位数和错误数。测试是开发机短时基准，不代表服务器承诺容量。')
    table(doc,['并发用户','HTTP 请求数','平均响应 ms','P95 响应 ms','最长响应 ms','错误'],[
      ['1','12','9.2','12.4','21.0','0'],['5','60','5.6','12.4','13.3','0'],['10','120','22.4','13.6','521.3','0'],['15','180','17.3','20.2','512.8','0'],['20','240','24.6','21.4','518.9','0'],['25','300','38.8','47.4','518.3','0'],['30','360','35.9','29.5','1011.6','0'],['40','480','41.5','27.8','1016.2','0'],['50','600','64.5','514.6','1021.4','0']])
    fig(doc,stress_chart,'图 17　分档并发压力测试平均响应与 P95；数据来自本机既有并发记录')
    para(doc,'观察：该次采样约 25–30 并发开始出现 P95/平均延迟上扬，50 并发 P95 到 514.6 ms、最大约 1.02 s；请求错误为 0。P95 与最大值显示约 0.5 s 的系统调度/负载长尾，故将 25–30 视为本机可见退化起点、50 视为明显退化点。样本量有限且机器硬件未记录，需在目标服务器做重复压测复核。')
    para(doc,'改进：已建立城市、类别、出行日期和行程明细索引；首页只加载少量近期/推荐行程；图片采用延迟加载；后端默认限本机运行。该轮没有可比的控制变量基线证明索引带来多少提升。后续可用 JMeter/Locust 重复多轮，逐级增压并采集 CPU/内存/SQLite 锁等待，再决定缓存、数据库迁移或部署扩容。')
    heading(doc,'5.5 容量测试',2)
    table(doc,['数据规模/操作','实际结果','判断'],[
      ['基础演示数据','13 条示例景点、3 条推荐行程','站点主要页面返回正常'],
      ['合成容量数据','向临时库增加 10,000 条记录，总计 10,013 条，SQLite 文件约 1.12 MiB','导入写入约 0.026 秒（仅本机生成数据计时）'],
      ['10,013 条下统计页','单并发 4 次请求：平均 13.0 ms，P95 15.4 ms，0 错误','聚合页面可用；样本少，结论仅作初步容量观察'],
      ['10,013 条下精确搜索','单并发 4 次请求：平均 9.6 ms，P95 13.6 ms，0 错误','索引筛选/搜索可用；未覆盖大范围模糊搜索最坏情况']])
    fig(doc,capacity_chart,'图 18　10,013 条容量数据下统计和精确搜索的平均响应与 P95')
    para(doc,'容量结论：在本机、1 万条景点数据下，SQLite 文件体积约 1.12 MiB，聚合统计与精确关键词搜索没有明显退化。数据库规模很小，不能外推到数百万记录或高并发生产系统。系统支持 Excel/CSV 批量导入，减少人工录入成本；需对 1 万行导入、重复数据比率、错误行回滚另做专项测试。')
    heading(doc,'5.6 测试记录边界',2)
    para(doc,'已执行内容：本机 HTTP 冒烟、导航页面和脚本资源检查、路线聚合、XLSX 上传、SQL 注入字符串和 XSS 转义、1 万条容量、urllib 并发分档、Locust 5 用户压测，以及隔离临时库中的景点单项/批量加入、自动排程、PNG 上传和起点坐标/开始时间接口集成流程；本节收录网站运行截图、Locust Web UI 结果截图和测试结果图。未执行内容：真实浏览器定位授权到行程重排、高德路线耗时的端到端人工验收、Win7/Win8/Linux 与百度/360浏览器逐格测试、外部安全扫描、JMeter 长时压力和系统资源监控。未执行项目应由实际测试人员补齐结果和证据，不得把矩阵计划支持值写成测试通过。')

    heading(doc,'附录 A　测试方案与执行记录',1)
    para(doc,'本附录将项目测试方案与执行记录纳入报告，结果按实测、待测分别标注。压力和容量数据来自本机开发环境，供课程验收复核，不作为生产环境容量保证。')
    heading(doc,'A.1 测试环境和限制',2)
    table(doc,['项目','测试记录'],[
      ['操作系统','当前 Windows 开发环境；未创建 Win7、Win8 或 Linux 虚拟机'],
      ['Python','项目要求 Python 3.10+；本机使用随桌面运行时提供的 Python'],
      ['Web 服务','Python Flask，127.0.0.1:5000'],
      ['数据库','SQLite；容量测试使用独立临时数据库'],
      ['浏览器','Google Chrome 实际打开首页并检查 Locust Web UI；Windows 10/Linux 与 Chrome、百度、360浏览器的逐格矩阵待测'],
      ['压测工具','Locust 2.47.0 Web UI，5 用户只读测试；早期并发分档由 ThreadPoolExecutor 执行']])
    heading(doc,'A.2 功能、安全与工具测试用例',2)
    table(doc,['编号','场景与操作','实测结果'],[
      ['TC-01','Chrome 打开首页、景点库、行程列表、统计页','首页可显示；主要页面 HTTP 检查通过'],
      ['TC-02','请求 /navigate?id=1 和 /static/navigation.js','均 HTTP 200；定位授权和地图 ETA 未端到端确认'],
      ['TC-03','搜索输入 ‘ OR 1=1 --','参数化查询未改变语义，未返回全表'],
      ['TC-04','景点介绍提交 <script>alert(1)</script>','标签转义为文本；代码检查确认删除路由只接受 POST，并有字段校验'],
      ['TC-05','上传一行 XLSX 示例并按名称搜索','导入与检索成功；1 万行专项待测'],
      ['TC-06','Locust 2.47.0，5 用户约 30 秒只读访问','165 请求、0 失败；平均 7.18 ms，P95 14 ms，最大 26 ms'],
      ['TC-07','临时库 10,013 条，统计和精确搜索各 4 次','统计 P95 15.4 ms；搜索 P95 13.6 ms；均 0 错误'],
      ['TC-08 至 TC-11','自动排程、图片上传、当前位置排程、批量加入','隔离测试通过；浏览器真实定位授权仍需人工验收']])
    heading(doc,'A.3 兼容性测试矩阵',2)
    table(doc,['操作系统','Google Chrome','百度浏览器','360 浏览器','说明'],[
      ['Windows 7','不支持/未测','不支持/未测','不支持/未测','项目 Python 3.10+ 运行目标不覆盖该系统'],
      ['Windows 8','不支持/未测','不支持/未测','不支持/未测','项目 Python 3.10+ 运行目标不覆盖该系统'],
      ['Windows 10','目标支持，待实测','目标支持，待实测','目标支持，待实测','未逐组合实际验证'],
      ['Linux（发行版待填）','目标支持，待实测','待确认浏览器发行版','待确认浏览器发行版','Python 3.10+ 可运行；浏览器兼容性待测']])
    para(doc,'兼容性验证应记录操作系统和浏览器完整版本，检查首页、景点搜索、日期表单、行程详情、统计页、图片和窄屏布局。未实际验证的组合保持“待实测”，不视为通过。')
    heading(doc,'A.4 压力测试原始分档结果',2)
    para(doc,'使用本机默认演示数据（13 个景点、3 条推荐行程）对首页执行并发 GET，每档每个 worker 请求 12 次。')
    table(doc,['并发用户','请求数','平均 ms','P95 ms','最长 ms','错误'],[
      ['1','12','9.2','12.4','21.0','0'],['5','60','5.6','12.4','13.3','0'],['10','120','22.4','13.6','521.3','0'],['15','180','17.3','20.2','512.8','0'],['20','240','24.6','21.4','518.9','0'],['25','300','38.8','47.4','518.3','0'],['30','360','35.9','29.5','1011.6','0'],['40','480','41.5','27.8','1016.2','0'],['50','600','64.5','514.6','1021.4','0']])
    para(doc,'观察结果：约 25–30 并发开始出现延迟抬升；50 并发 P95 为 514.6 ms、最长约 1.02 秒，该轮没有 HTTP 错误。样本为开发机短时测试，硬件信息未采集；索引和首页数据量优化已经加入，但没有索引前后对照实验，不能量化优化收益。建议在目标环境做至少 5 分钟分级压测，并在退化点附近以 5 用户步长复测，同时采集 CPU、内存和 SQLite 锁等待。')
    heading(doc,'A.5 容量测试与导入边界',2)
    table(doc,['场景','实测结果','结论及限制'],[
      ['合成数据集','13 条示例 + 10,000 条合成景点，共 10,013 条；SQLite 约 1.12 MiB；生成写入约 0.026 秒','只代表本机生成数据计时'],
      ['城市/类别统计','单并发 4 次，平均 13.0 ms，P95 15.4 ms，0 错误','可正常返回，样本量少'],
      ['精确关键词搜索','单并发 4 次，平均 9.6 ms，P95 13.6 ms，0 错误','未覆盖最坏模糊搜索'],
      ['批量导入','一行 XLSX 已实测；实现上限 5,000 行、上传 1 MB、解压 12 MB','1 万行导入、重复数据和错误行回滚仍待专项测试']])
    para(doc,'本机 1 万条记录下，统计和精确搜索没有明显退化；该结果不能外推到百万条或多用户生产场景。XLSX/CSV 批量导入用于减少手工录入，程序读取首张工作表的单元格值，不执行宏或公式。')
    heading(doc,'A.6 后续测试项',2)
    para(doc,'待补充：完成 Windows 10/Linux 与 Chrome、百度、360浏览器逐格实测；Locust 连续至少 5 分钟分级增压并记录资源曲线；对 1 万行导入、重复记录、无效行和文件体积边界做专项测试；公网部署前增加 CSRF、身份认证、权限、日志和依赖安全检查。')

    heading(doc,'六、总结与改进方向',1)
    para(doc,'项目完成旅游景点与路线管理的基本闭环，覆盖任务书强调的数据库增删改查、UML 静态与动态模型、统计分析、导航、批量导入和测试记录。系统可在获得浏览器定位许可后把起点和目标景点交给高德地图，并提供步行、驾车和公交路线入口；耗时由外部地图服务实时计算。HTTP 级导航页面检查已通过，端到端定位与耗时仍需真实浏览器验收。')
    para(doc,'后续优先事项：完成人工定位授权和地图路线耗时验收；在学校指定的 Windows/Linux 与 Chrome/百度/360组合中完成兼容性矩阵；对首页、模糊搜索和 Excel 导入执行长时压测；为多用户公网部署增加登录鉴权、CSRF token、审计日志、HTTPS 和生产 WSGI/反向代理。')
    heading(doc,'附录 B　启动步骤与 Excel 表头',1)
    para(doc,'在 VS Code 打开“轻行程运行版”文件夹后，在终端执行 .\\.venv\\Scripts\\python.exe app.py，访问 http://127.0.0.1:5000。景点页的“导航”入口需允许浏览器定位；选择步行、驾车或公交后，高德地图页面提供路线和预计耗时。自定义景点可在编辑页设置 GCJ-02 经纬度。批量导入 Excel/CSV 的表头可为：name | city | category | ticket | visit_hours | description | image_url | longitude | latitude。SQLite 数据文件默认位于 instance/trip_planner.db。')
    heading(doc,'附录 C　图片来源与许可',1)
    para(doc,'网站图片通过 Wikimedia Commons Special:FilePath 端点加载。使用前请在 Commons 页面确认作者与许可条款；照片在浏览器能访问外网时显示，断网时保留背景样式。')
    table(doc,['景点照片','作者','许可','来源页面'],[
      ['黄鹤楼','Windmemories','CC BY-SA 4.0','https://commons.wikimedia.org/wiki/File:20240621_Yellow_Crane_Tower.jpg'],
      ['东湖','Fxqf','CC BY-SA 4.0','https://commons.wikimedia.org/wiki/File:Wuhan_East_Lake_02.jpg'],
      ['湖北省博物馆','风之清扬','CC BY-SA 3.0','https://commons.wikimedia.org/wiki/File:Hubei_Provincial_Museum.JPG'],
      ['户部巷','Panoramio 上传者','CC BY-SA 3.0（文件页）','https://commons.wikimedia.org/wiki/File:Hubu_Alley,_Wuchang,_Wuhan,_Hubei,_China,_430000_-_panoramio_(45).jpg'],
      ['归元禅寺','Gugganij','依 Commons 文件页许可','https://commons.wikimedia.org/wiki/File:Guiyuan_temple_Wuhan1.jpg'],
      ['故宫','World3000','CC BY-SA 3.0','https://commons.wikimedia.org/wiki/File:Forbidden_City,_Beijing.jpg'],
      ['天坛','Agarnier1','CC BY-SA 3.0','https://commons.wikimedia.org/wiki/File:Temple_of_Heaven_Beijing.JPG'],
      ['颐和园','Lettucecup','CC BY-SA 4.0','https://commons.wikimedia.org/wiki/File:Summer_Palace,_Beijing.jpg'],
      ['八达岭长城','Marek Śliwecki','CC BY-SA 4.0','https://commons.wikimedia.org/wiki/File:Badaling_-_Great_Wall_of_China.jpg'],
      ['外滩','Justin Talbot-Jones','CC BY 2.0','https://commons.wikimedia.org/wiki/File:ShanghaiBund.jpg'],
      ['豫园','Don-kun','CC BY 3.0','https://commons.wikimedia.org/wiki/File:Shanghai_Yuyuan.JPG'],
      ['上海迪士尼','Csiiiyu','CC0 1.0','https://commons.wikimedia.org/wiki/File:%E4%B8%8A%E6%B5%B7%E8%BF%AA%E5%A3%AB%E5%B0%BC.jpg']])
    para(doc,'更多实现说明与逐项测试用例见项目目录 docs/系统设计与UML.md 和 docs/测试方案.md。Locust 汇总 CSV 保存在 reports/locust_ui_run.csv；封面个人信息、兼容性实测版本和仍待执行的截图须按实际课程要求补全。')

    doc.core_properties.title='旅游路线规划系统专业方向综合实践报告'; doc.core_properties.subject='轻行程系统的需求、设计、实现与测试'; doc.core_properties.author='待填写'
    doc.save(OUT); print(OUT)

if __name__=='__main__': main()
