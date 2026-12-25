from pathlib import Path
from copy import deepcopy
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import glob
import ast
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
doc=Document()
sec=doc.sections[0]
sec.top_margin=sec.bottom_margin=Cm(2.3)
sec.left_margin=sec.right_margin=Cm(2.5)
for name in ("Normal","Title","Heading 1","Heading 2","Heading 3"):
    style=doc.styles[name]
    style.font.name="宋体"
    style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"),"宋体")
    style.font.color.rgb=RGBColor.from_string("203B33" if name!="Normal" else "222222")
doc.styles["Normal"].font.size=Pt(11)
doc.styles["Normal"].paragraph_format.space_after=Pt(6)
doc.styles["Normal"].paragraph_format.line_spacing=1.35
doc.styles["Title"].font.size=Pt(22)
doc.styles["Heading 1"].font.size=Pt(16)
doc.styles["Heading 2"].font.size=Pt(13)
footer=sec.footer.paragraphs[0]
footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
field=OxmlElement("w:fldSimple"); field.set(qn("w:instr"),"PAGE"); footer._p.append(field)
def p(t): return doc.add_paragraph(t)
def h(t,n=1): return doc.add_heading(t,n)
def table(headers,rows):
    t=doc.add_table(rows=1,cols=len(headers)); t.style="Table Grid"
    for c,v in zip(t.rows[0].cells,headers): c.text=str(v)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for row in rows:
        for c,v in zip(t.add_row().cells,row): c.text=str(v)
    return t
def figure(path,caption,width=15):
    path=ROOT/path
    if path.exists():
        para=doc.add_paragraph(); para.alignment=WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(str(path),width=Cm(width))
        cap=doc.add_paragraph(caption); cap.alignment=WD_ALIGN_PARAGRAPH.CENTER
        cap.runs[0].font.size=Pt(9)

def use_case_figure():
    im=Image.new("RGB",(1200,650),"white"); draw=ImageDraw.Draw(im)
    font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",25)
    draw.rounded_rectangle((260,25,930,625),radius=12,outline="#547566",width=3)
    draw.text((475,35),"轻行程系统",font=font,fill="#203b33")
    actors=[(105,190,"旅行者"),(1080,420,"维护者")]
    for x,y,label in actors:
        draw.ellipse((x-18,y-48,x+18,y-12),outline="#214f45",width=3)
        draw.line((x,y-12,x,y+35),fill="#214f45",width=3)
        draw.line((x-30,y+5,x+30,y+5),fill="#214f45",width=3)
        draw.line((x-25,y+65,x,y+35,x+25,y+65),fill="#214f45",width=3)
        draw.text((x,y+70),label,font=font,anchor="mt",fill="#203b33")
    cases=[(420,125,"筛选推荐",0),(420,250,"规划行程",0),(420,375,"查看预算",0),(420,500,"导出行程",0),
           (760,180,"维护景点",1),(760,325,"批量导入",1),(760,470,"调整景点",1)]
    for x,y,label,actor in cases:
        ax,ay,_=actors[actor]
        draw.line((ax+(30 if actor==0 else -30),ay+5,x+(-110 if actor==0 else 110),y),fill="#82978a",width=2)
    for x,y,label,_ in cases:
        draw.ellipse((x-110,y-35,x+110,y+35),fill="#eaf1eb",outline="#547566",width=3)
        draw.text((x,y),label,font=font,anchor="mm",fill="#203b33")
    stream=BytesIO(); im.save(stream,format="PNG"); stream.seek(0)
    para=doc.add_paragraph(); para.alignment=WD_ALIGN_PARAGRAPH.CENTER
    para.add_run().add_picture(stream,width=Cm(15))
    cap=doc.add_paragraph("图 2　主要参与者与用例"); cap.alignment=WD_ALIGN_PARAGRAPH.CENTER

h("计算机科学与技术学院课程项目成绩单")
p("课程名称　团队激励与沟通")
table(["姓名","性别","学号","班级"],[["","","",""],["电话","","综合成绩",""],["成绩等级","","",""]])
table(["考核项目","分值"],[["软件系统运行情况","20"],["软件系统完善程度","20"],["问题答辩","40"],["工作态度与独立工作能力","10"],["报告规范","10"]])
p("成绩等级　A 90–100，A− 85–89，B+ 82–84，B 78–81，B− 75–77，C+ 72–74，C 68–71，C− 64–67，D 60–63，F 低于 60。")
doc.add_page_break()
title=doc.add_paragraph("轻行程旅游路线规划系统",style="Title"); title.alignment=WD_ALIGN_PARAGRAPH.CENTER
p("团队激励与沟通课程项目报告").alignment=WD_ALIGN_PARAGRAPH.CENTER
h("摘要")
p("轻行程面向个人出游和小规模路线规划。系统使用 Python、SQLite 和浏览器页面管理景点与行程，支持批量导入、坐标排序、每日时间估算、预算汇总和地图导航入口。升级后加入 2-opt 路线改进、每日开放时间约束、站内坐标示意、兴趣与票价筛选，以及行程导出。系统以本机运行和课程演示为目标，交通耗时采用估算，实时导航由外部地图提供。")
p("关键词　旅游规划；路线优化；时间排程；SQLite；课程实践")
h("目录")
for t in ["一、系统概述","二、需求与同类产品比较","三、系统设计与 UML 建模","四、功能实现与优化","五、运行与测试记录","六、课程实践中的激励与沟通","七、总结与改进方向","附录 A　运行与数据导入","附录 B　核心源码与答辩说明","附录 C　答辩记录"]: p(t)
doc.add_page_break()
h("一、系统概述")
h("1.1 选题与目标",2)
p("旅游路线规划需要同时考虑景点位置、游览时长、门票和出发时间。信息分散时，用户需要反复整理路线与预算。本项目选取任务书中的旅游推荐网站方向，将景点维护、行程规划和费用估算放在同一套本地系统中。")
h("1.2 范围与使用者",2)
p("主要使用者是个人旅行者和维护景点资料的本地用户。系统提供北京、上海、武汉示例数据，可自行维护景点。地图定位需要用户授权，在线图片和高德路线页面需要网络。当前系统没有账户和多人权限管理。")
h("二、需求与同类产品比较")
h("2.1 功能需求",2)
table(["模块","需求与处理"],[["景点库","新增、编辑、删除、搜索、城市筛选、图片上传及批量导入"],["行程","创建、编辑、加入景点、调整顺序、移除景点"],["规划","按坐标排序，估算路程与时间，检查每日开放窗口"],["预算","汇总门票与其他预计费用，提示剩余或超支"],["推荐与输出","按城市、类别和单站票价筛选，导出 CSV 或打印"]])
h("2.2 同类方案比较",2)
p("比较依据为产品公开介绍。高德地图侧重交通路线与途经点，携程提供旅游行程助手及旅游产品服务，Wanderlog 提供行程地图、预算和协作工具。轻行程适合本地数据维护和算法教学，商业服务覆盖仍有明显差距。")
table(["产品","主要特点","与本项目的关系"],[["高德地图","交通路线、途经点、实时路线信息","轻行程通过链接打开地图，站内展示坐标示意"],["携程","旅行规划、旅游产品和订单服务","轻行程提供基础排程，暂无预订与交易"],["Wanderlog","地图行程、费用管理、协作","轻行程支持本地预算，暂无多人协作"],["轻行程","本地 SQLite、可编辑资料、批量导入","部署简单，需自行维护资料与开放时间"]])
p("资料见高德路线规划帮助、携程行程助手和 Wanderlog 产品介绍。比较依据公开功能说明，未进行同条件性能测评。")
h("2.3 质量要求",2)
p("输入数据需经过服务端校验，数据库查询使用参数绑定，页面输出进行 HTML 转义。系统应保留已有行程数据，并在缺少坐标或时间冲突时给出可理解的提示。")
h("三、系统设计与 UML 建模")
h("3.1 技术架构",2)
p("浏览器提交请求，Python HTTP 服务根据路径处理表单和查询，通过 SQLite 保存数据，再返回 HTML。CSS 负责页面布局，JavaScript 处理定位、批量选择和打印。数据库连接由上下文管理器提交或回滚并关闭。")
figure("docs/report_figures/architecture.png","图 1　系统架构与请求数据流")
h("3.2 参与者与用例",2)
use_case_figure()
table(["参与者","用例","主要结果"],[["旅行者","选择景点并创建行程","保存行程与景点关联"],["旅行者","自动规划或手动调整","更新顺序并显示估算时间"],["本地维护者","维护景点和导入数据","校验后写入景点表"],["旅行者","查看预算与导出","得到费用汇总或行程文件"],["外部地图","接收导航链接","展示交通路线和预计耗时"]])
h("3.3 静态模型",2)
p("attractions 保存景点名称、城市、类别、门票、游览时长、坐标、图片及每日开放时间。plans 保存行程名称、日期、预算、其他预计费用、开始时间和交通方式。plan_items 通过行程 ID 与景点 ID 关联两者，并保存排序值。")
figure("docs/report_figures/class_model.png","图 3　核心实体关系示意，新增字段见正文")
table(["实体","主要属性","主要操作"],[["Attraction","名称、城市、票价、坐标、开放时间","增删改查、筛选、导入"],["Plan","标题、日期、预算、交通方式","创建、编辑、排程、导出"],["PlanItem","plan_id、attraction_id、sort_order","关联、移动、移除"]])
h("3.4 动态模型",2)
p("创建行程时，浏览器提交名称、城市、日期和景点列表。服务端验证日期、预算和景点城市归属，写入行程及关联，再计算顺序。校验失败时返回错误页面，数据库事务回滚。")
figure("docs/report_figures/sequence.png","图 4　创建行程顺序图")
figure("docs/report_figures/activity.png","图 5　创建行程活动图")
h("四、功能实现与优化")
h("4.1 景点与行程维护",2)
p("景点可按名称和城市搜索，支持图片上传及 Excel、CSV 导入。行程详情可编辑日期、预算和备注，支持上移、下移与移除单站。手动调整后刷新页面保持顺序；再次自动规划或加入景点会重新排序。")
h("4.2 路线优化",2)
p("系统根据经纬度计算球面距离，先采用就近选择生成顺序，再通过 2-opt 尝试反转路径片段。每次只接受缩短距离的调整，最多迭代 20 轮，超过 100 站跳过 2-opt。未设置起点时保留首站。算法针对开放路线，不能保证全局最优。")
p("缺少景点坐标时保留已有顺序。估算距离使用球面距离乘以 1.3 的道路系数。步行、驾车和公共交通采用不同的平均速度与附加时间，真实道路距离和路况需通过导航页面查看。")
h("4.3 开放时间与排程",2)
p("景点可填写每日开放和闭馆时间，两项须同时有效且开放早于闭馆。排程先计算到达时间，遇到尚未开放时等待，遇到午休时段调整时间。无法在当天完成时尝试顺延，仍无法安排时显示时间冲突。系统按每日相同开放窗口估算，节假日、每周闭馆和预约时段需人工核实。")
h("4.4 站内示意、推荐与导出",2)
p("路线示意图按坐标绘制编号与连线，缺少坐标的站点不连接相邻路段。推荐页按城市、兴趣类别和单站门票上限筛选，优先显示低票价景点。行程可下载 UTF-8 CSV，浏览器打印功能可保存 PDF。示意图不包含底图和真实道路。")
h("4.5 安全与数据处理",2)
p("SQL 使用参数绑定，输出使用 HTML 转义，删除操作使用 POST。导入限制文件大小和行数，图片上传检查格式。CSV 导出对可能被电子表格解释为公式的文本添加前缀。定位需用户主动授权，保存的起点可在行程详情清除。公网部署还需完善账户、权限、跨站请求防护和传输安全。")
h("4.6 页面与使用流程",2)
figure("docs/screenshots/运行首页.png","图 6　已有首页运行截图")
figure("docs/screenshots/更新后景点库.png","图 7　景点库历史运行截图")
figure("docs/screenshots/自动排程行程.png","图 8　自动排程历史运行截图")
p("以上截图来自升级前的项目记录，用于说明已有页面。新增推荐、开放时间和导出页面尚无独立截图记录。")
h("五、运行与测试记录")
h("5.1 本轮回归结果",2)
p("使用独立临时 SQLite 数据库和本机 HTTP 服务执行了 6 项自动化测试，均通过。测试覆盖主要页面、行程编辑和预算校验、景点排序与移除、交通方式保存、2-opt、开放窗口、导出和示意图。测试记录来自本轮开发时的执行结果。")
table(["测试","结果"],[["编辑与预算校验","通过，非法数值返回 400"],["主要页面","通过，页面返回 200"],["开放时间与导出","通过，非法开放窗口被拒绝，CSV 可读取"],["排序与只读详情","通过，保留全部站点，查看不改变顺序"],["移动、移除与交通方式","通过，更新持久化"],["2-opt 与时间窗口","通过，样例路线缩短，冲突得到提示"]])
h("5.2 历史压力与容量记录",2)
p("此前本机短时测试对首页进行了 1 至 50 并发分档。50 并发时平均响应 64.5 ms，P95 为 514.6 ms，600 次请求无错误。历史容量测试使用 10,013 条景点记录，统计和精确搜索分别采样 4 次，P95 为 15.4 ms 和 13.6 ms。数据来自 docs/测试方案.md，升级后尚未重新压测。")
figure("docs/report_figures/stress_test_results.png","图 9　历史并发测试结果")
figure("docs/report_figures/capacity_test_results.png","图 10　历史容量测试结果")
h("5.3 验证范围",2)
p("自动化测试未覆盖真实浏览器定位授权、打印效果和外部地图路线。Windows、Linux 与不同浏览器组合仍需实机逐项确认。短时测试样本无法代表长期生产负载。")
h("六、课程实践中的激励与沟通")
h("6.1 阶段目标",2)
p("任务书要求一人一题独立完成。可将工作拆分为需求建模、功能开发、测试和报告四个阶段，每阶段以可演示成果检查进度。遇到问题时记录现象、复现步骤和处理结果，通过阶段成果保持学习动力。")
h("6.2 指导沟通",2)
p("向指导教师汇报时依次说明完成内容、演示证据、当前问题和下一步计划。收到验收意见后记录修改范围与复验结果。实际沟通日期、教师意见和验收结果须据实填写。")
table(["日期与阶段","意见或问题","修改措施","复验结果"],[["","","",""],["","","",""]])
h("6.3 人工参与与 AI 辅助",2)
p("本次对话中，用户提出项目完善、竞品比较、路线优化和报告要求。AI 助手参与代码实现、修改、自动化测试和报告编写。现有记录无法确认用户独立编写了哪些函数。答辩时应根据本人实际操作、修改记录和理解情况说明个人贡献。")
h("七、总结与改进方向")
p("系统已形成景点维护、路线规划、时间估算、预算管理和导出的基本流程。路线优化能够在示例中减少折返，开放时间窗口有助于发现明显冲突。后续可接入有授权的地图服务获取道路耗时，增加每周营业日与预约时段，扩展协作权限，并在目标设备上完成浏览器兼容与长时压力测试。")
h("参考资料")
for t in ["武汉科技大学计算机科学与技术学院《2023级团队激励与沟通课程项目任务书》，2026年9月26日。","高德地图帮助中心，路线规划，https://maps.amap.com/ssr/doc/route-plan","携程，行程助手，https://www.ctrip.com/tripplanner/","Wanderlog，Plan a trip，https://wanderlog.com/plan-a-trip","项目材料　app.py、static/、tests/test_trip_planning.py、docs/测试方案.md。图片来源见 docs/图片来源.md。"]: p(t)
h("附录 A　运行与导入")
p("在项目根目录执行 python app.py，访问 http://127.0.0.1:5000。首次启动创建 SQLite 数据库，已有数据库会添加升级所需字段。回归测试命令为 python -m unittest discover -s tests -v。")
p("导入文件首行包含 name、city，其他可用列包括 category、ticket、visit_hours、description、image_url、longitude、latitude。单次最多 5000 行。开放时间在景点编辑页维护。")
h("附录 B　核心源码与答辩说明")
p("以下代码从项目根目录 app.py 提取，行号对应本次生成报告时的源码。阅读时可在编辑器中按函数名定位。接口接收数据库连接和景点记录，展示层通过行程详情读取保存的结果。")
source=(ROOT/"app.py").read_text(encoding="utf8")
source_lines=source.splitlines()
tree=ast.parse(source)
functions={node.name:node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))}
def code_lines(start,end):
    for number in range(start,end+1):
        para=doc.add_paragraph()
        para.paragraph_format.space_after=Pt(0)
        para.paragraph_format.line_spacing=1.0
        para.paragraph_format.keep_with_next=False
        run=para.add_run(f"{number:>4}  {source_lines[number-1]}")
        run.font.name="Consolas"; run.font.size=Pt(8)
        run.font.color.rgb=RGBColor.from_string("263B35")
def function_excerpt(name,description,question):
    node=functions[name]
    h(f"{name}　app.py 第 {node.lineno} 行",2)
    p(description)
    start=min([node.lineno]+[d.lineno for d in node.decorator_list])
    code_lines(start,node.end_lineno)
    p("答辩练习　"+question)
function_excerpt("db","返回 SQLite 连接的上下文管理器。调用方在 with 块中执行查询和写入，正常退出提交，异常退出回滚，最后关闭连接。","为什么需要 finally？")
function_excerpt("distance_km","输入两个包含经纬度的记录，使用球面距离公式返回公里数。任一坐标缺失时返回 None。","为什么球面距离无法代表实际道路距离？")
function_excerpt("optimize_stops","读取行程景点，按距离选择下一站，再调用 improve_route，最后将排序值写回 plan_items。没有起点时保留当前首站。","排序结果保存在哪张表？")
function_excerpt("improve_route","对开放路线尝试反转片段，比较片段两端的距离变化。仅接受距离缩短的调整，最多执行 20 轮，超过 100 站时跳过。","为什么 2-opt 不能保证全局最优？")
function_excerpt("schedule_stops","输入景点顺序、交通方式、开始时间和可选起点，返回每日时间安排与估算公里数。函数考虑开放窗口、午休和每日安排上限，无法安排时返回冲突标记。","缺少坐标或景点开放时间不匹配时如何处理？")
function_excerpt("route_diagram","将经纬度投影到 SVG 画布，按站点顺序绘制连线和编号。缺少坐标的路段不连线，图中距离和形状仅供示意。","站内示意图为什么不能提供实时导航？")
function_excerpt("parse_xlsx","读取 XLSX 压缩包内的工作表和字符串数据，返回表头及记录。导入入口随后校验字段和行数。","为什么读取表格时需要限制解压后的大小？")
handler=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="Handler")
get=next(n for n in handler.body if isinstance(n,ast.FunctionDef) and n.name=="do_GET")
export=next(n for n in ast.walk(get) if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=="export")
h("行程 CSV 导出",2)
p("读取保存的景点顺序，生成时间表，并通过 CSV 写入器输出带 UTF-8 标记的文件。文本字段在写入前处理电子表格公式前缀。")
code_lines(export.lineno,export.end_lineno)
init=functions["init_db"]
h("数据库表结构",2)
p("初始化函数创建景点、行程和关联表。以下展示建表语句的开头，后续初始化还包含索引与已有数据库字段迁移。")
schema=next(n for n in ast.walk(init) if isinstance(n,ast.Constant) and isinstance(n.value,str) and "CREATE TABLE IF NOT EXISTS attractions" in n.value)
code_lines(schema.lineno,schema.end_lineno)
post=next(n for n in handler.body if isinstance(n,ast.FunctionDef) and n.name=="do_POST")
edit=next(n for n in ast.walk(post) if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=="match")
h("行程编辑与景点调整",2)
p("do_POST 根据请求路径识别编辑和景点调整操作。下列片段验证输入、更新行程，或调整关联表中的顺序。")
code_lines(edit.lineno,edit.end_lineno)
p("答辩练习　为什么更新语句使用问号占位符？")
h("核心调用关系",2)
p("浏览器提交表单后，Handler.do_POST 校验数据并调用数据库操作。自动规划调用 optimize_stops，随后调用 improve_route。详情页由 do_GET 读取顺序，调用 schedule_stops 和 route_diagram 生成时间表与示意图。")
h("附录 C　答辩记录单")
p("课程名称　团队激励与沟通　　　专业　软件工程")
p("设计题目　轻行程旅游路线规划系统")
table(["项目","填写"],[[x,""] for x in ["姓名","学号","班级","答辩时间","答辩地点","答辩记录人"]])
table(["答辩问答记录"],[[""],[""],[""]])
doc.save(ROOT/"轻行程_团队激励与沟通_完整报告含核心代码.docx")
