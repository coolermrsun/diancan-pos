import sqlite3
import os
from datetime import datetime, timedelta


def _get_db_dir():
    """
    返回 restaurant.db 应存放的目录。
    - 安卓端（Kivy）：使用应用的 user_data_dir（可写的应用私有存储目录）
    - 桌面端（开发调试）：使用本脚本所在目录
    """
    try:
        from kivy.app import App
        app = App.get_running_app()
        if app is not None:
            return app.user_data_dir
    except Exception:
        pass
    return os.path.dirname(os.path.abspath(__file__))


def get_db_path():
    return os.path.join(_get_db_dir(), 'restaurant.db')


def get_connection():
    """返回一个 SQLite 数据库连接。"""
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def initialize_database():
    """
    若数据表不存在则创建。
    首次运行时写入默认设置和清理日期。
    不使用外部 SQL 文件 —— 全部自包含。
    """
    conn = get_connection()
    try:
        c = conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS RestaurantSettings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                restaurant_name TEXT,
                address TEXT,
                phone TEXT,
                logo_path TEXT,
                default_delivery_charge REAL DEFAULT 0,
                default_service_charge REAL DEFAULT 0,
                history_retention_days INTEGER DEFAULT 1,
                admin_pin TEXT DEFAULT '2580',
                custom_receipt_message TEXT DEFAULT '',
                printer_mac TEXT DEFAULT ''
            )
        """)
        
        # 迁移 RestaurantSettings 表结构
        cols = [row[1] for row in c.execute("PRAGMA table_info(RestaurantSettings)").fetchall()]
        if 'default_delivery_charge' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN default_delivery_charge REAL DEFAULT 0")
        if 'default_service_charge' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN default_service_charge REAL DEFAULT 0")
        if 'history_retention_days' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN history_retention_days INTEGER DEFAULT 1")
        if 'admin_pin' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN admin_pin TEXT DEFAULT '2580'")
        if 'custom_receipt_message' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN custom_receipt_message TEXT DEFAULT ''")
        if 'printer_mac' not in cols:
            c.execute("ALTER TABLE RestaurantSettings ADD COLUMN printer_mac TEXT DEFAULT ''")

        c.execute("""
            CREATE TABLE IF NOT EXISTS Menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name TEXT UNIQUE,
                price REAL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS Customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT,
                phone TEXT,
                address TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS Bills (
                bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER,
                bill_date TEXT,
                bill_time TEXT,
                subtotal_amount REAL DEFAULT 0,
                delivery_charge REAL DEFAULT 0,
                service_charge REAL DEFAULT 0,
                total_amount REAL,
                paid INTEGER DEFAULT 0,
                FOREIGN KEY(customer_id) REFERENCES Customers(id) ON DELETE CASCADE
            )
        """)

        # 迁移 Bills 表结构
        cols = [row[1] for row in c.execute("PRAGMA table_info(Bills)").fetchall()]
        if 'subtotal_amount' not in cols:
            c.execute("ALTER TABLE Bills ADD COLUMN subtotal_amount REAL DEFAULT 0")
        if 'delivery_charge' not in cols:
            c.execute("ALTER TABLE Bills ADD COLUMN delivery_charge REAL DEFAULT 0")
        if 'service_charge' not in cols:
            c.execute("ALTER TABLE Bills ADD COLUMN service_charge REAL DEFAULT 0")
        if 'paid' not in cols:
            # 0 = 未收，1 = 已收
            c.execute("ALTER TABLE Bills ADD COLUMN paid INTEGER DEFAULT 0")

        c.execute("""
            CREATE TABLE IF NOT EXISTS BillItems (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_id INTEGER,
                item_name TEXT,
                price REAL,
                quantity INTEGER,
                subtotal REAL,
                note TEXT DEFAULT '',
                FOREIGN KEY(bill_id) REFERENCES Bills(bill_id) ON DELETE CASCADE
            )
        """)

        # 迁移 BillItems：新增菜品备注列
        cols = [row[1] for row in c.execute("PRAGMA table_info(BillItems)").fetchall()]
        if 'note' not in cols:
            c.execute("ALTER TABLE BillItems ADD COLUMN note TEXT DEFAULT ''")

        c.execute("""
            CREATE TABLE IF NOT EXISTS LastCleanup (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cleanup_date TEXT
            )
        """)

        # 首次运行时写入默认数据
        c.execute("SELECT COUNT(*) as count FROM LastCleanup")
        if c.fetchone()['count'] == 0:
            today = datetime.now().strftime("%Y-%m-%d")
            c.execute("INSERT INTO LastCleanup (cleanup_date) VALUES (?)", (today,))

        c.execute("SELECT COUNT(*) as count FROM RestaurantSettings")
        if c.fetchone()['count'] == 0:
            c.execute(
                """INSERT INTO RestaurantSettings 
                   (restaurant_name, address, phone, logo_path, default_delivery_charge, default_service_charge, history_retention_days, admin_pin, custom_receipt_message, printer_mac) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("餐厅名称", "在此填写地址", "+1 555-0100", "", 0.0, 0.0, 1, "2580", "", "")
            )

        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def perform_daily_cleanup():
    """包装函数：调用 perform_history_cleanup，复用基于设置的历史保留清理逻辑。"""
    perform_history_cleanup()


# ─── 设置 ──────────────────────────────────────────────────────────────────────

def get_settings():
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT * FROM RestaurantSettings ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


def save_settings(name, address, phone, logo_path, delivery_charge=0.0, service_charge=0.0, custom_receipt_message='', printer_mac=''):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT COUNT(*) as count FROM RestaurantSettings")
        if c.fetchone()['count'] == 0:
            c.execute(
                """INSERT INTO RestaurantSettings 
                   (restaurant_name, address, phone, logo_path, default_delivery_charge, default_service_charge, custom_receipt_message, printer_mac) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (name, address, phone, logo_path, float(delivery_charge), float(service_charge), custom_receipt_message, printer_mac)
            )
        else:
            c.execute(
                """UPDATE RestaurantSettings SET 
                   restaurant_name=?, address=?, phone=?, logo_path=?, 
                   default_delivery_charge=?, default_service_charge=?, custom_receipt_message=?, printer_mac=?""",
                (name, address, phone, logo_path, float(delivery_charge), float(service_charge), custom_receipt_message, printer_mac)
            )
        conn.commit()
    finally:
        conn.close()


# ─── 菜单 ──────────────────────────────────────────────────────────────────────

def get_menu_items():
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT * FROM Menu ORDER BY item_name")
        return [dict(row) for row in c.fetchall()]
    finally:
        conn.close()


def search_menu_items(query):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT * FROM Menu WHERE item_name LIKE ? ORDER BY item_name", (f"%{query}%",))
        return [dict(row) for row in c.fetchall()]
    finally:
        conn.close()


def add_menu_item(name, price):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("INSERT INTO Menu (item_name, price) VALUES (?, ?)", (name, float(price)))
        conn.commit()
        return True, "菜品添加成功。"
    except sqlite3.IntegrityError:
        return False, "该菜品已存在。"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def update_menu_item(item_id, name, price):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("UPDATE Menu SET item_name=?, price=? WHERE id=?", (name, float(price), item_id))
        conn.commit()
        return True, "菜品更新成功。"
    except sqlite3.IntegrityError:
        return False, "该菜品名称已存在。"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def delete_menu_item(item_id):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("DELETE FROM Menu WHERE id=?", (item_id,))
        conn.commit()
        return True, "菜品已删除。"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ─── 账单 ──────────────────────────────────────────────────────────────────────

def save_bill(customer_name, phone, address, items, subtotal_amount, delivery_charge=0.0, service_charge=0.0):
    """
    items：字典列表，每个字典包含键：item_name、price、quantity、subtotal
    返回：(bill_id, bill_date, bill_time)
    """
    total_amount = subtotal_amount + float(delivery_charge) + float(service_charge)
    conn = get_connection()
    try:
        c = conn.cursor()

        c.execute(
            "INSERT INTO Customers (customer_name, phone, address) VALUES (?, ?, ?)",
            (customer_name, phone, address)
        )
        customer_id = c.lastrowid

        now = datetime.now()
        bill_date = now.strftime("%Y-%m-%d")
        bill_time = now.strftime("%I:%M %p")

        c.execute(
            "INSERT INTO Bills (customer_id, bill_date, bill_time, subtotal_amount, delivery_charge, service_charge, total_amount) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (customer_id, bill_date, bill_time, subtotal_amount, float(delivery_charge), float(service_charge), total_amount)
        )
        bill_id = c.lastrowid

        for item in items:
            c.execute(
                "INSERT INTO BillItems (bill_id, item_name, price, quantity, subtotal, note) VALUES (?, ?, ?, ?, ?, ?)",
                (bill_id, item['item_name'], item['price'], item['quantity'], item['subtotal'],
                 (item.get('note') or '').strip())
            )

        # 新建账单时自动清理历史数据
        _perform_history_cleanup_with_cursor(c)

        conn.commit()
        return bill_id, bill_date, bill_time
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def update_bill(bill_id, customer_name, items, subtotal_amount, delivery_charge=0.0, service_charge=0.0):
    """
    修改已有账单：更新顾客名称、金额、明细（含菜品备注）。保留原单号、日期和时间。
    返回：(success: bool, message: str)
    """
    total_amount = float(subtotal_amount) + float(delivery_charge) + float(service_charge)
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT customer_id FROM Bills WHERE bill_id=?", (bill_id,))
        row = c.fetchone()
        if not row:
            return False, "账单不存在。"
        customer_id = row['customer_id']

        c.execute("UPDATE Customers SET customer_name=? WHERE id=?", (customer_name, customer_id))
        c.execute(
            "UPDATE Bills SET subtotal_amount=?, delivery_charge=?, service_charge=?, total_amount=? WHERE bill_id=?",
            (float(subtotal_amount), float(delivery_charge), float(service_charge), total_amount, bill_id)
        )
        c.execute("DELETE FROM BillItems WHERE bill_id=?", (bill_id,))
        for item in items:
            c.execute(
                "INSERT INTO BillItems (bill_id, item_name, price, quantity, subtotal, note) VALUES (?, ?, ?, ?, ?, ?)",
                (bill_id, item['item_name'], item['price'], item['quantity'], item['subtotal'],
                 (item.get('note') or '').strip())
            )
        conn.commit()
        return True, f"账单 #{bill_id} 已更新。"
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()


def delete_bill(bill_id):
    """删除账单及其明细；若顾客记录已无账单引用则一并删除。返回 (success, message)。"""
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("SELECT customer_id FROM Bills WHERE bill_id=?", (bill_id,))
        row = c.fetchone()
        if not row:
            return False, "账单不存在。"
        customer_id = row['customer_id']

        c.execute("DELETE FROM BillItems WHERE bill_id=?", (bill_id,))
        c.execute("DELETE FROM Bills WHERE bill_id=?", (bill_id,))
        c.execute(
            "DELETE FROM Customers WHERE id=? AND id NOT IN (SELECT DISTINCT customer_id FROM Bills)",
            (customer_id,)
        )
        conn.commit()
        return True, f"账单 #{bill_id} 已删除。"
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()


# ─── 历史 ──────────────────────────────────────────────────────────────────────

def get_todays_bills():
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("""
            SELECT b.bill_id, cu.customer_name, b.bill_time, b.total_amount,
                   COALESCE(b.paid, 0) AS paid
            FROM Bills b
            JOIN Customers cu ON b.customer_id = cu.id
            WHERE b.bill_date = ?
            ORDER BY b.bill_id DESC
        """, (today,))
        return [dict(row) for row in c.fetchall()]
    finally:
        conn.close()


def search_todays_bills(term):
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        c = conn.cursor()
        pat = f"%{term}%"
        c.execute("""
            SELECT b.bill_id, cu.customer_name, b.bill_time, b.total_amount,
                   COALESCE(b.paid, 0) AS paid
            FROM Bills b
            JOIN Customers cu ON b.customer_id = cu.id
            WHERE b.bill_date = ? AND (cu.customer_name LIKE ? OR CAST(b.bill_id AS TEXT) LIKE ?)
            ORDER BY b.bill_id DESC
        """, (today, pat, pat))
        return [dict(row) for row in c.fetchall()]
    finally:
        conn.close()


def set_bill_paid(bill_id, paid=1):
    """设置账单收款状态：paid=1 已收，paid=0 未收。返回 (success, message)。"""
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("UPDATE Bills SET paid=? WHERE bill_id=?", (1 if paid else 0, bill_id))
        if c.rowcount == 0:
            conn.rollback()
            return False, "账单不存在。"
        conn.commit()
        return True, ("已标记为已收。" if paid else "已标记为未收。")
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()


def get_bill_details(bill_id):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("""
            SELECT b.bill_id, b.bill_date, b.bill_time, b.subtotal_amount,
                   b.delivery_charge, b.service_charge, b.total_amount,
                   COALESCE(b.paid, 0) AS paid,
                   cu.customer_name, cu.phone, cu.address
            FROM Bills b
            JOIN Customers cu ON b.customer_id = cu.id
            WHERE b.bill_id = ?
        """, (bill_id,))
        bill_info = c.fetchone()
        if not bill_info:
            return None

        c.execute("""
            SELECT item_name, price, quantity, subtotal, COALESCE(note, '') AS note
            FROM BillItems WHERE bill_id = ?
        """, (bill_id,))
        items = c.fetchall()

        return {
            'info': dict(bill_info),
            'items': [dict(row) for row in items]
        }
    finally:
        conn.close()


# ─── 历史保留辅助函数 ──────────────────────────────────────────────────────────

def _perform_history_cleanup_with_cursor(c):
    try:
        c.execute("SELECT history_retention_days FROM RestaurantSettings ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        retention_days = row['history_retention_days'] if row and row['history_retention_days'] is not None else 1
        
        threshold_date = datetime.now() - timedelta(days=retention_days - 1)
        threshold_str = threshold_date.strftime("%Y-%m-%d")
        
        c.execute("DELETE FROM Bills WHERE bill_date < ?", (threshold_str,))
        c.execute("DELETE FROM BillItems WHERE bill_id NOT IN (SELECT bill_id FROM Bills)")
        c.execute("DELETE FROM Customers WHERE id NOT IN (SELECT DISTINCT customer_id FROM Bills)")
    except Exception as e:
        print(f"内联清理出错：{e}")


def perform_history_cleanup():
    conn = get_connection()
    try:
        c = conn.cursor()
        _perform_history_cleanup_with_cursor(c)
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"清理出错：{e}")
    finally:
        conn.close()


def update_history_retention(days):
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("UPDATE RestaurantSettings SET history_retention_days = ?", (int(days),))
        conn.commit()
    finally:
        conn.close()
