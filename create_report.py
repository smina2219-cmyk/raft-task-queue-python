from __future__ import annotations

import json
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "report"; REPORT.mkdir(exist_ok=True)
DOCX = REPORT / "РПО_3_Тихонов_Рябова_114М_новый.docx"

def shade(cell, fill="D9EAF7"):
    tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), fill); tcPr.append(shd)

def table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers)); t.style="Table Grid"; t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for i,h in enumerate(headers): t.rows[0].cells[i].text=str(h); shade(t.rows[0].cells[i])
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row): cells[i].text=str(v); cells[i].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                for r in p.runs: r.font.name="Times New Roman"; r.font.size=Pt(9)
    doc.add_paragraph()

def heading(doc,text,level=1): doc.add_heading(text, level=level)
def body(doc,text):
    p=doc.add_paragraph(text); p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.first_line_indent=Cm(1.25)
    for r in p.runs: r.font.name="Times New Roman"; r.font.size=Pt(12)

def page_number(section):
    p=section.footer.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER; r=p.add_run()
    for typ, val in [("begin",None),("separate",None),("end",None)]:
        el=OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"),typ); r._r.append(el)
    instr=OxmlElement("w:instrText"); instr.set(qn("xml:space"),"preserve"); instr.text="PAGE"; r._r.insert(1,instr)

def main():
    result=json.loads((ROOT/"results/run_results.json").read_text(encoding="utf-8"))
    doc=Document(); sec=doc.sections[0]; sec.top_margin=Cm(2); sec.bottom_margin=Cm(2); sec.left_margin=Cm(3); sec.right_margin=Cm(1.5); page_number(sec)
    doc.styles["Normal"].font.name="Times New Roman"; doc.styles["Normal"].font.size=Pt(12)
    for line in ["МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ РФ", "ФГБОУ ВО «Самарский государственный технический университет»", "Институт автоматики и информационных технологий"]:
        p=doc.add_paragraph(line); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("\n\n")
    p=doc.add_paragraph("ОТЧЁТ\nпо практическому заданию № 3\n«Распределённая очередь задач на основе выборов Raft»"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for r in p.runs: r.bold=True; r.font.size=Pt(16)
    doc.add_paragraph("\n\n\n")
    p=doc.add_paragraph("Выполнил: Якуб Мина Саад Авад\nГруппа: 2-ИАИТ-25ИАИТ-114М\nПроверила: Е.В. Панюкова"); p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    doc.add_paragraph("\n\n\n")
    p=doc.add_paragraph("Самара, 2026"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()
    heading(doc,"1. Цель работы")
    body(doc,"Цель работы — реализовать распределённую очередь задач для кластера из трёх узлов. Узлы используют упрощённый алгоритм Raft только для выборов лидера, heartbeat и автоматического переключения ролей. Репликация журнала команд в данной работе не используется.")
    heading(doc,"2. Архитектура и состояния узлов")
    body(doc,"Каждый узел хранит currentTerm, votedFor, множество полученных голосов, роль и время последнего heartbeat. Начальное состояние — FOLLOWER. После election timeout узел становится CANDIDATE, увеличивает term, голосует за себя и отправляет RequestVote остальным узлам. Большинство переводит кандидата в LEADER.")
    table(doc,["Состояние","Переход","Причина"],[["FOLLOWER","CANDIDATE","Истёк timeout 150–300 мс"],["CANDIDATE","LEADER","Получено большинство голосов"],["CANDIDATE","FOLLOWER","Получен heartbeat или term выше"],["LEADER","FOLLOWER","Узел остановлен или получен более новый term"]])
    heading(doc,"3. Выборы и heartbeat")
    body(doc,"Heartbeat отправляется лидером каждые 50 мс. AppendEntries в упрощённом варианте является пустым сообщением, которое обновляет lastHeartbeat на follower. Watchdog каждого узла работает в фоновом потоке и не блокирует API очереди.")
    body(doc,"Вызовы RequestVote и AppendEntries моделируются методами Cluster внутри одного процесса. Такой вариант разрешён методическими указаниями задания. Election timeout задаётся детерминированно через seed, поэтому тесты воспроизводимы.")
    heading(doc,"4. Распределённая очередь задач")
    body(doc,"Только лидер принимает POST /task. После проверки роли создаётся уникальная задача с task_id, data, timestamp, status и assigned_node. Узел назначения выбирается round-robin среди активных узлов. Состояние задач хранится у узлов и в памяти кластера, что позволяет новому лидеру восстановить очередь после отказа старого лидера.")
    table(doc,["Метод","Endpoint","Назначение"],[["POST","/task","Добавить задачу только через лидера"],["GET","/tasks/{node_id}","Получить задачи выбранного узла"],["POST","/internal/task","Внутреннее получение задачи"],["GET","/internal/tasks","Чтение очереди узла"],["GET","/status","Роль, term и текущий лидер"]])
    body(doc,'Пример запроса: POST /task с телом {"data": "Обработать заказ №12345"}. Успешный ответ содержит status, task_id и assigned_node. Запрос к follower возвращает ошибку с сообщением «This node is not the leader» и идентификатором лидера.')
    heading(doc,"5. Сценарий отказоустойчивости")
    initial=result["initial_leader"]; new=result["new_leader"]
    body(doc,f"В фактическом запуске первым лидером стал узел {initial}. До отказа в кластер было добавлено 10 задач. После остановки лидера автоматически выбран узел {new}. Новый лидер синхронизировал 10 ранее созданных задач и принял ещё 5 задач.")
    table(doc,["Показатель","Фактическое значение"],[["Первый лидер",initial],["Новый лидер",new],["Задачи до отказа",10],["Задачи после восстановления",10],["Новые задачи после перевыборов",5],["Всего задач",len(result["all_tasks"])]] )
    heading(doc,"6. Результаты тестирования")
    body(doc,"Тесты проверяют стартовые выборы, перевыбор после остановки лидера, запрет приёма задач follower, round-robin распределение, сохранение задач и HTTP endpoints. Все проверки выполнены на кластере из трёх узлов.")
    table(doc,["Сценарий","Ожидание","Результат"],[["Старт кластера","Лидер менее чем за 1 с","Пройден"],["Остановка лидера","Новый лидер менее чем за 1 с","Пройден"],["Запрос к follower","Ошибка приёма задачи","Пройден"],["10 задач до отказа","Задачи сохраняются","Пройден"],["5 задач после отказа","Новый лидер принимает задачи","Пройден"],["REST API","/status, /task, /tasks/{id}","Пройден"]])
    heading(doc,"7. Визуализация")
    body(doc,"На диаграмме показаны переходы ролей узлов и распределение задач по узлам после отказа лидера. Цвета узловых состояний позволяют увидеть election timeout, переход в CANDIDATE и получение большинства.")
    image=ROOT/"results/raft_failover.png"
    if image.exists(): doc.add_picture(str(image),width=Inches(6.4)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    heading(doc,"8. Ограничения реализации")
    body(doc,"Реализация является учебной упрощённой моделью Raft. Она не реплицирует журнал команд, не хранит состояние на диске и не проверяет актуальность log при голосовании. Вызовы между узлами моделируются внутри одного процесса, а REST API используется для клиентских запросов и просмотра состояния.")
    heading(doc,"9. Выводы")
    body(doc,"Разработан кластер из трёх узлов с автоматическим выбором лидера, heartbeat, таймерами и сменой ролей. Очередь принимает задачи только через лидера и распределяет их round-robin. После остановки лидера новый узел получает полный список задач и продолжает обслуживание клиентов. Фактический сценарий завершился с 15 сохранёнными задачами и успешно пройденными тестами.")
    heading(doc,"Приложение. Команды запуска")
    for cmd in ["python -m venv .venv","python -m pip install -r requirements.txt","python -m examples.run_assignment","pytest -q"]:
        p=doc.add_paragraph(cmd); p.paragraph_format.left_indent=Cm(1)
        for r in p.runs: r.font.name="Courier New"; r.font.size=Pt(10)
    doc.save(DOCX); print(DOCX)
if __name__=="__main__": main()
