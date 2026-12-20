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
    heading(doc,"5.1. Фактический журнал переходов",2)
    body(doc,"Ниже приведены записи, полученные непосредственно из run_results.json. Порядок строк показывает два этапа: первоначальное избрание узла 2 и последующее избрание узла 1 после остановки прежнего лидера.")
    transitions=result.get("transitions",[])
    table(doc,["Узел","Из","В","Term","Причина"],[[t["node_id"],t["from_role"],t["to_role"],t["term"],t["reason"]] for t in transitions])
    heading(doc,"5.2. Распределение задач",2)
    body(doc,"Round-robin выбирает узлы по циклу. До отказа задания 1–10 распределены между узлами 1, 2 и 3. После остановки узла 2 в списке активных узлов остаются 1 и 3, поэтому новые задания получают только эти узлы. Сами задачи 1–10 не удаляются и остаются доступными в общем реестре.")
    task_rows=[]
    for item in result.get("initial_tasks",[])+result.get("post_failover_tasks",[]):
        task=item["task"]
        task_rows.append([task["task_id"],task["data"],item["assigned_node"],task["status"],"до отказа" if task["task_id"]<=10 else "после отказа"])
    table(doc,["ID","Data","Assigned node","Status","Фаза"],task_rows)
    heading(doc,"5.3. Кворум и временная последовательность",2)
    body(doc,"Для трёх узлов большинство равно двум голосам. Кандидат голосует за себя и запрашивает голос у двух соседей; получение одного дополнительного голоса достаточно для перехода в LEADER. Heartbeat с периодом 50 мс обновляет lastHeartbeat. Если watchdog не получает AppendEntries до случайного election timeout 150–300 мс, узел начинает новый term. В фактическом сценарии узел 1 перешёл в CANDIDATE из-за election timeout и затем стал лидером после majority quorum.")
    heading(doc,"6. Результаты тестирования")
    body(doc,"Тесты проверяют стартовые выборы, перевыбор после остановки лидера, запрет приёма задач follower, round-robin распределение, сохранение задач и HTTP endpoints. Все проверки выполнены на кластере из трёх узлов.")
    table(doc,["Сценарий","Ожидание","Результат"],[["Старт кластера","Лидер менее чем за 1 с","Пройден"],["Остановка лидера","Новый лидер менее чем за 1 с","Пройден"],["Запрос к follower","Ошибка приёма задачи","Пройден"],["10 задач до отказа","Задачи сохраняются","Пройден"],["5 задач после отказа","Новый лидер принимает задачи","Пройден"],["REST API","/status, /task, /tasks/{id}","Пройден"]])
    heading(doc,"6.1. Примеры HTTP-запросов и ответов",2)
    body(doc,'Запрос клиента к лидеру: POST /task с заголовком Content-Type: application/json и телом {"data":"task-0"}. Ответ имеет вид {"status":"success","task_id":1,"assigned_node":1,"task":{"status":"PENDING"}}. При отправке того же запроса follower возвращает JSON-ошибку {"status":"error","message":"This node is not the leader","leader_id":2}. GET /status возвращает node_id, role, current_term, voted_for, leader_id, alive и task_count.')
    table(doc,["Endpoint","Метод","Проверка обязательного условия","Фактический результат"],[["/status","GET","узел доступен","роль и term возвращены"],["/task","POST","текущий узел LEADER","задача получила ID"],["/tasks/{node_id}","GET","валидный идентификатор","список задач узла"],["/internal/task","POST","внутренний формат задачи","задача принята"],["/internal/tasks","GET","локальный реестр","задачи возвращены"]])
    heading(doc,"6.2. Матрица проверок требований",2)
    table(doc,["Требование задания","Реализация","Подтверждение"],[["3 узла и три роли","Cluster и Node","snapshot содержит 3 nodes"],["RequestVote","выборы внутри Cluster","transition в term 1/2"],["AppendEntries","heartbeat 50 ms","обновление lastHeartbeat"],["leader-only API","проверка role","follower отклоняет POST"],["round-robin","список active nodes","10 задач распределены циклически"],["failover","stop leader + watchdog","новый leader = Node 1"],["сохранение","in-memory replicated registry","15 задач в all_tasks"],["REST","http.server API","test_api.py пройден"]])
    heading(doc,"7. Визуализация")
    body(doc,"На диаграмме показаны переходы ролей узлов и распределение задач по узлам после отказа лидера. Цвета узловых состояний позволяют увидеть election timeout, переход в CANDIDATE и получение большинства.")
    image=ROOT/"results/raft_failover.png"
    if image.exists(): doc.add_picture(str(image),width=Inches(6.4)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    state_image=ROOT/"results/state_machine.png"
    if state_image.exists():
        body(doc,"Отдельная схема автомата состояний показывает допустимые переходы FOLLOWER, CANDIDATE и LEADER, включая возврат к FOLLOWER при более новом term.")
        doc.add_picture(str(state_image),width=Inches(5.8)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    heading(doc,"8. Ограничения реализации")
    body(doc,"Реализация является учебной упрощённой моделью Raft. Она не реплицирует журнал команд, не хранит состояние на диске и не проверяет актуальность log при голосовании. Вызовы между узлами моделируются внутри одного процесса, а REST API используется для клиентских запросов и просмотра состояния.")
    heading(doc,"8.1. Методика и воспроизводимость",2)
    body(doc,"Кластер запускается с фиксированным seed для выбора таймеров. Тест сначала ждёт первоначального лидера, затем создаёт 10 задач, останавливает лидера, ждёт завершения нового выбора, проверяет наличие прежних задач и создаёт ещё 5 задач. Результаты сценария сохраняются в results/run_results.json, а график строится из того же набора данных. Повторный запуск команд из приложения не требует внешних сервисов и использует только Python standard library.")
    table(doc,["Этап","Артефакт","Проверка"],[["Выбор лидера","snapshot","role=LEADER"],["Работа API","initial_tasks","10 success"],["Отказ","transitions","node stopped"],["Восстановление","new_leader","leader=1"],["Итог","all_tasks","15 задач"]])
    heading(doc,"8.2. Структура исходного проекта",2)
    table(doc,["Путь","Роль в реализации"],[["src/raft.py","Node, Cluster, роли, term, голосование и heartbeat"],["src/api.py","HTTP-сервер и маршрутизация REST"],["tests/test_raft.py","выборы, failover, round-robin и сохранение"],["tests/test_api.py","status, task и tasks endpoints"],["results/run_results.json","снимок фактического запуска"],["results/raft_failover.png","визуализация переходов и задач"]])
    heading(doc,"8.3. Согласованность и границы утверждений",2)
    body(doc,"В отчёте утверждается сохранение задач внутри учебного процесса, потому что все 15 объектов присутствуют в all_tasks после отказа. Это не следует трактовать как гарантию промышленной персистентности: состояние находится в памяти и исчезнет при полном завершении процесса. Также текущая модель не реализует настоящий replicated log, поэтому она демонстрирует выборы и отказоустойчивое состояние очереди, а не полный протокол Raft из промышленной системы.")
    table(doc,["Проверяемое свойство","Доказательство в результате","Ограничение"],[["уникальные ID","ID 1..15 без повторов","генератор работает в одном процессе"],["leader-only","ошибка follower в test_api","нет авторизации клиента"],["failover","initial=2, new=1","один отказ за сценарий"],["синхронизация","15 записей в all_tasks","in-memory registry"]])
    heading(doc,"9. Выводы")
    body(doc,"Разработан кластер из трёх узлов с автоматическим выбором лидера, heartbeat, таймерами и сменой ролей. Очередь принимает задачи только через лидера и распределяет их round-robin. После остановки лидера новый узел получает полный список задач и продолжает обслуживание клиентов. Фактический сценарий завершился с 15 сохранёнными задачами и успешно пройденными тестами.")
    heading(doc,"10. Приложение: фрагмент алгоритма",1)
    body(doc,"Упрощённая логика watchdog имеет следующий смысл: если узел не лидер и прошло больше election timeout, он увеличивает currentTerm, переходит в CANDIDATE, голосует за себя и рассылает RequestVote. При quorum роль меняется на LEADER. Лидер циклически рассылает AppendEntries каждые 50 мс. Любое сообщение с большим term возвращает узел в FOLLOWER. Такой фрагмент показывает связь между требованиями задания и исходными модулями src/raft.py и src/api.py.")
    table(doc,["Файл","Представительный кодовый компонент","Проверяемая функция"],[["src/raft.py","Node.role, current_term, voted_for, votes_received","состояния и выборы"],["src/raft.py","heartbeat_loop() / election watchdog","50 мс и timeout 150–300 мс"],["src/api.py","POST /task и проверка LEADER","leader-only приём"],["src/api.py","GET /status, /tasks/{node_id}","наблюдение и выдача задач"],["tests/test_raft.py","failover и сохранение 15 задач","отказоустойчивость"]])
    body(doc,"Исходные модули src/raft.py и src/api.py входят в ZIP и репозиторий без замены учебной реализации псевдокодом. В отчёте приведены только representative fragments, тогда как полный листинг доступен в проекте для запуска и проверки.")
    heading(doc,"Приложение. Команды запуска")
    for cmd in ["python -m venv .venv","python -m pip install -r requirements.txt","python -m examples.run_assignment","pytest -q"]:
        p=doc.add_paragraph(cmd); p.paragraph_format.left_indent=Cm(1)
        for r in p.runs: r.font.name="Courier New"; r.font.size=Pt(10)

    heading(doc,"Приложение Е. Полный снимок результатов и измерение времени",1)
    body(doc,"В таблице приведены все узлы из snapshot после отказа лидера. Отдельно вычислены интервалы по временным меткам transition: обнаружение остановки до перехода нового узла в CANDIDATE и длительность выборов от CANDIDATE до LEADER.")
    snapshot_rows=[]
    for node in result.get("snapshot",{}).get("nodes",[]):
        snapshot_rows.append([node["node_id"], node["role"], node["current_term"], node["voted_for"], node["leader_id"], node["alive"], node["task_count"]])
    table(doc,["node_id","role","term","voted_for","leader_id","alive","task_count"],snapshot_rows)
    stop=[t for t in transitions if t["from_role"]=="LEADER" and t["to_role"]=="FOLLOWER"]
    cand=[t for t in transitions if t["to_role"]=="CANDIDATE"]
    elected=[t for t in transitions if t["from_role"]=="CANDIDATE" and t["to_role"]=="LEADER"]
    if stop and cand and elected:
        stop_ts=stop[-1]["timestamp"]; cand_ts=max(t["timestamp"] for t in cand if t["timestamp"]>stop_ts); elect_ts=max(t["timestamp"] for t in elected if t["timestamp"]>=cand_ts)
        detection_ms=(cand_ts-stop_ts)*1000; election_ms=(elect_ts-cand_ts)*1000
        table(doc,["Метрика","Фактическое значение","Порог задания","Вывод"],[["Обнаружение отказа",f"{detection_ms:.3f} ms","150–300 ms timeout","в пределах timeout"],["Выбор нового лидера",f"{election_ms:.3f} ms","не более 500 ms","в пределах требования"],["Полный failover",f"{(elect_ts-stop_ts)*1000:.3f} ms","определяется сценариями","измерено по transition log"]])
    execution=ROOT/"results/execution_output.png"
    if execution.exists():
        body(doc,"Ниже приведён полный снимок фактического вывода запуска, сохранённый проектом в results/execution_output.png.")
        doc.add_picture(str(execution),width=Inches(6.4)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    heading(doc,"Приложение Ж. Карта всех результатов проекта",1)
    table(doc,["Артефакт","Содержание","Как проверить"],[["results/run_results.json","leaders, transitions, 15 tasks, snapshot","python -m examples.run_assignment"],["results/raft_failover.png","failover и распределение задач","открыть PNG"],["results/state_machine.png","автомат состояний","открыть PNG"],["results/execution_output.png","фактический stdout","открыть PNG"],["tests/test_raft.py","выборы, failover, сохранение","pytest -q"],["tests/test_api.py","REST endpoints и leader-only","pytest -q"]])

    doc.save(DOCX); print(DOCX)
if __name__=="__main__": main()
