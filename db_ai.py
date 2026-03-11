import sys
import sqlite3
from gigachat import GigaChat
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QLineEdit, QPushButton, QLabel)
from PyQt5.QtCore import QThread, pyqtSignal

# ==========================================
# 1. РАБОТА С БАЗОЙ ДАННЫХ
# ==========================================
def init_db():
    conn = sqlite3.connect('office.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL
        )
    ''')
    
    cursor.execute('SELECT COUNT(*) FROM inventory')
    if cursor.fetchone()[0] == 0:
        items = [
            ('Ноутбук Apple MacBook', 'Техника', 5, 150000),
            ('Монитор Dell 27"', 'Техника', 10, 35000),
            ('Кресло офисное', 'Мебель', 15, 12000),
            ('Кофемашина', 'Кухня', 2, 45000),
            ('Принтер HP', 'Техника', 3, 25000)
        ]
        cursor.executemany('INSERT INTO inventory (item_name, category, quantity, price) VALUES (?, ?, ?, ?)', items)
        conn.commit()
    conn.close()

def get_db_summary():
    conn = sqlite3.connect('office.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM inventory')
    rows = cursor.fetchall()
    conn.close()
    
    context = "Список товаров на складе:\n"
    for r in rows:
        context += f"- {r[1]} (Категория: {r[2]}, Кол-во: {r[3]}, Цена: {r[4]} руб.)\n"
    return context

# ==========================================
# 2. ПОТОК ДЛЯ GIGACHAT
# ==========================================
class GigaWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, auth_token, question, context):
        super().__init__()
        self.auth_token = auth_token
        self.question = question
        self.context = context

    def run(self):
        try:
            # Убеждаемся, что ключ в правильной кодировке и без лишних пробелов
            token = self.auth_token.strip().encode('utf-8').decode('utf-8')
            
            with GigaChat(credentials=token, verify_ssl_certs=False) as giga:
                prompt = (
                    f"Данные из базы:\n{self.context}\n"
                    f"Вопрос: {self.question}\n"
                    "Ответь на русском языке."
                )
                
                response = giga.chat(prompt)
                self.finished.emit(response.choices[0].message.content)
        except Exception as e:
            self.error.emit(f"Ошибка кодировки или связи: {str(e)}")

# ==========================================
# 3. GUI ПРИЛОЖЕНИЕ
# ==========================================
class InventoryApp(QWidget):
    def __init__(self):
        super().__init__()
        # Вставьте сюда ваш 'Авторизационные данные' из кабинета Сбера
        self.GIGA_AUTH = "MDE5YzUxYTYtZTYzMy03MWY3LWE5MjQtYzk0OTM2NWNmZjI1OmViMzA1ZjJhLWE5YjUtNGZlOS04ZjhkLWU2M2JiOTY1YmNmOA==" 
        
        init_db()
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Складской ИИ-Помощник (GigaChat)')
        self.resize(700, 500)

        layout = QVBoxLayout()

        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setStyleSheet("background-color: #f9f9f9; font-size: 13px;")
        layout.addWidget(self.chat_area)

        self.status_label = QLabel("Статус: Готов к работе")
        layout.addWidget(self.status_label)

        input_box = QHBoxLayout()
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("Например: Какой самый дорогой товар на складе?")
        self.user_input.returnPressed.connect(self.process_question)
        input_box.addWidget(self.user_input)

        self.btn_send = QPushButton("Отправить")
        self.btn_send.clicked.connect(self.process_question)
        self.btn_send.setStyleSheet("background-color: #00C805; color: white; font-weight: bold;")
        input_box.addWidget(self.btn_send)

        layout.addLayout(input_box)
        self.setLayout(layout)
        
        self.chat_area.append("<b>Система:</b> База данных склада подключена. Чем помочь?\n")

    def process_question(self):
        text = self.user_input.text().strip()
        if not text: return
        
        if self.GIGA_AUTH == "MDE5YzUxYTYtZTYzMy03MWY3LWE5MjQtYzk0OTM2NWNmZjI1OmYwMGFlOThhLTQ0YjUtNDczZC1iOWQ5LTViZDAyYWYzYjRjNw==":
            self.chat_area.append("<b style='color:red;'>Ошибка:</b> Не указан ключ авторизации GigaChat!")
            return

        self.chat_area.append(f"<b>Вы:</b> {text}")
        self.user_input.clear()
        
        self.set_loading(True)
        
        # Получаем данные из БД и запускаем ИИ
        db_data = get_db_summary()
        self.worker = GigaWorker(self.GIGA_AUTH, text, db_data)
        self.worker.finished.connect(self.handle_response)
        self.worker.error.connect(self.handle_error)
        self.worker.start()

    def handle_response(self, text):
        self.chat_area.append(f"<b>GigaChat:</b> {text}\n")
        self.set_loading(False)

    def handle_error(self, err):
        self.chat_area.append(f"<b style='color:red;'>Ошибка:</b> {err}\n")
        self.set_loading(False)

    def set_loading(self, is_loading):
        self.btn_send.setEnabled(not is_loading)
        self.user_input.setEnabled(not is_loading)
        self.status_label.setText("GigaChat анализирует данные..." if is_loading else "Статус: Готов")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = InventoryApp()
    ex.show()
    sys.exit(app.exec_())