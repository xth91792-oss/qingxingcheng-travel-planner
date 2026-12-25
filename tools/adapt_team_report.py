from pathlib import Path
from copy import deepcopy
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
import glob

root = Path(__file__).resolve().parents[1]
source = root / '旅游路线规划系统专业方向综合实践报告.docx'
task = Document(glob.glob('C:/Users/HP/Downloads/*团队激励*.docx')[0])
doc = Document(source)

def replace_paragraph(p, old, new):
    if old not in p.text:
        return
    # Preserve paragraph formatting and the first run's character formatting.
    text = p.text.replace(old, new)
    if p.runs:
        p.runs[0].text = text
        for run in p.runs[1:]:
            run.text = ''
    else:
        p.add_run(text)

for p in doc.paragraphs:
    replace_paragraph(p, '专业方向综合实践', '团队激励与沟通')
    replace_paragraph(p, '在 VS Code 打开“轻行程运行版”文件夹后，在终端执行 .\\.venv\\Scripts\\python.exe app.py', '在项目根目录打开 VS Code 终端，执行 python app.py（Python 3.10 及以上）')
    replace_paragraph(p, '六、总结与改进方向', '七、总结与改进方向')
    replace_paragraph(p, '更多实现说明与逐项测试用例见项目目录 docs/系统设计与UML.md 和 docs/测试方案.md。Locust 汇总 CSV 保存在 reports/locust_ui_run.csv；封面个人信息、兼容性实测版本和仍待执行的截图须按实际课程要求补全。', '实现说明与逐项测试用例见项目目录 docs/系统设计与UML.md 和 docs/测试方案.md。Locust 汇总 CSV 保存在 reports/locust_ui_run.csv。个人信息和待测项目应按实际情况补充。')

abstract = next(p for p in doc.paragraphs if p.text.strip() == '摘要')
title = abstract.insert_paragraph_before('轻行程旅游路线规划系统', style='Title')
title.alignment = WD_ALIGN_PARAGRAPH.CENTER

# Use the task's grading sheet and preserve the teacher's blank score fields.
first_table = doc.tables[0]._tbl
first_table.getparent().replace(first_table, deepcopy(task.tables[0]._tbl))

anchor = next(p for p in doc.paragraphs if p.text.strip() == '七、总结与改进方向' and p.style.name.startswith('Heading'))
def before(text, style=None):
    p = anchor.insert_paragraph_before(text, style=style)
    return p

before('六、课程实践中的激励与沟通方案', 'Heading 1')
before('本课题按任务书要求采用一人一题的独立完成方式。以下方案将任务拆解、反馈沟通与自我激励用于开发过程，并为教师验收后的修改提供记录方法。具体沟通时间、教师意见和修改结果须按实际发生情况填写。')
before('1. 阶段目标与自我激励', 'Heading 2')
before('将工作分为需求建模、功能实现、测试验证和报告整理四阶段。每阶段以可展示的成果作为完成依据，分别检查用例与数据关系、景点和行程功能、测试证据、报告与答辩材料。完成阶段目标后记录进度与遇到的问题，通过可见成果维持学习动力；遇到阻碍时缩小任务范围，优先验证关键路径。')
before('2. 指导教师沟通与反馈闭环', 'Heading 2')
before('选题时说明实际应用场景和独立完成范围。进度汇报采用“已完成内容、演示证据、当前问题、下一步计划”的顺序。对验收意见逐条记录影响范围、修改措施和验证结果，修改后提交复验。涉及需求变更时先确认优先级，再调整计划。')
before('3. 交流记录与改进依据', 'Heading 2')
before('建议使用下列记录格式。当前材料未提供教师实际反馈或验收记录，记录应在沟通后据实补充。')
table = doc.add_table(rows=1, cols=4)
table.style = 'Table Grid'
for c, t in zip(table.rows[0].cells, ['日期与阶段', '问题或意见', '处理措施', '复验结果']):
    c.text = t
table.add_row()
anchor._p.addprevious(table._tbl)
toc = next(p for p in doc.paragraphs if p.text.strip() == '七、总结与改进方向' and not p.style.name.startswith('Heading'))
toc.insert_paragraph_before('六、课程实践中的激励与沟通方案', style=toc.style)

doc.add_page_break()
doc.add_heading('武汉科技大学计算机科学与技术学院答辩记录单', level=1)
doc.add_paragraph('课程名称：团队激励与沟通                         专业：软件工程')
doc.add_paragraph('设计题目：轻行程旅游路线规划系统')
doc._body._body.insert(-1, deepcopy(task.tables[1]._tbl))
doc.add_paragraph('答辩问答及时间、地点、记录人由现场据实填写。空间不足可另附页。')
out = root / '轻行程_团队激励与沟通课程项目报告.docx'
doc.save(out)
print(out)
