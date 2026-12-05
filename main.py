import os
os.environ['KIVY_WINDOW'] = 'sdl2'

import sqlite3
from datetime import datetime, date
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView

# Mas sakto sa Android kapag may keyboard
Window.softinput_mode = 'below_target'


class POSApp(App):
    def build(self):
        self.conn = sqlite3.connect("tindahan_bago.db")
        self.cur = self.conn.cursor()
        self.make_db()
        self.cart = {}
        self.total = 0
        self.pending_code = ""
        self.pending_name = ""
        self.pending_price = 0
        self.paid = False
        self.expiry_popup = None

        main = BoxLayout(orientation='vertical', padding=10, spacing=8)
        main.add_widget(Label(text='SARI-SARI STORE', font_size=42, bold=True, size_hint_y=0.1))

        grid = GridLayout(cols=2, spacing=8, size_hint_y=0.85)
        menus = [
            ("1. BENTA", (0.1, 0.6, 0.9, 1), self.show_benta),
            ("2. ADD PRODUCT", (0, 0.7, 0.2, 1), self.show_add),
            ("3. TINGNAN STOCK", (0.9, 0.6, 0.1, 1), self.show_stock),
            ("6. EDIT PRODUCT", (0.6, 0.4, 0.9, 1), self.show_edit),
            ("7. PALIT / RETURN", (0.9, 0.5, 0, 1), self.show_return),
            ("10. SEARCH", (0.2, 0.7, 0.7, 1), self.show_search),
            ("11. DELETE", (1, 0.2, 0.2, 1), self.show_delete),
            ("12. EXPIRY ALERT", (0.85, 0.2, 0.4, 1), self.show_expiry_alert),
            ("9. EXIT", (0.9, 0.1, 0.1, 1), self.stop),
        ]
        for txt, col, fn in menus:
            b = Button(text=txt, font_size=30, background_color=col)
            b.bind(on_press=fn)
            grid.add_widget(b)
        main.add_widget(grid)

        Clock.schedule_once(lambda dt: self.check_expiring_products(show_if_empty=False), 0.5)
        return main

    def make_db(self):
        self.cur.execute(
            "CREATE TABLE IF NOT EXISTS products (code TEXT PRIMARY KEY, name TEXT, price REAL, stock INTEGER, expiry TEXT)"
        )
        self.cur.execute("PRAGMA table_info(products)")
        cols = [r[1] for r in self.cur.fetchall()]
        if "expiry" not in cols:
            self.cur.execute("ALTER TABLE products ADD COLUMN expiry TEXT")

        self.cur.execute("CREATE TABLE IF NOT EXISTS resibo (id INTEGER PRIMARY KEY AUTOINCREMENT, total REAL, bayad REAL, sukli REAL, items TEXT)")
        self.conn.commit()

    def generate_auto_code(self, name=""):
        clean = "".join(ch for ch in name.upper() if ch.isalnum())[:4] or "ITEM"
        idx = 1
        while True:
            candidate = f"{clean}-{idx}"
            self.cur.execute("SELECT 1 FROM products WHERE code=?", (candidate,))
            if not self.cur.fetchone():
                return candidate
            idx += 1

    def get_products(self):
        self.cur.execute("SELECT code, name, price, stock, expiry FROM products")
        return self.cur.fetchall()

    def get_expiring_items(self, days_threshold=7):
        today = date.today()
        alerts = []
        for code, name, price, stock, expiry_str in self.get_products():
            if not expiry_str:
                continue
            try:
                exp_date = datetime.strptime(expiry_str.strip(), "%Y-%m-%d").date()
                days_left = (exp_date - today).days
                if days_left <= days_threshold:
                    alerts.append((code, name, stock, expiry_str.strip(), days_left))
            except ValueError:
                continue
        alerts.sort(key=lambda x: x[4])
        return alerts

    def _scroll_by(self, scrollview, delta):
        scrollview.scroll_y = max(0.0, min(1.0, scrollview.scroll_y + delta))

    def _build_expiry_content(self, show_if_empty=True, msg_text=""):
        alerts = self.get_expiring_items(days_threshold=7)
        if not alerts and not show_if_empty:
            return None

        box = BoxLayout(orientation='vertical', spacing=8)
        if not alerts:
            box.add_widget(Label(text="Walang product na mag-e-expire sa loob ng 7 araw.", font_size=30))
            if msg_text:
                box.add_widget(Label(text=msg_text, size_hint_y=None, height=46, font_size=26))
            return box

        box.add_widget(Label(text=f"May {len(alerts)} item(s) na expired / malapit na:", size_hint_y=None, height=44, font_size=26, bold=True))

        sc = ScrollView(do_scroll_x=False, size_hint_y=0.45)
        list_box = BoxLayout(orientation='vertical', spacing=8, size_hint_y=None, padding=(4, 4))
        list_box.bind(minimum_height=list_box.setter('height'))

        for code, name, stock, exp_str, days_left in alerts:
            if days_left < 0:
                status = f"EXPIRED NA ({abs(days_left)}d ago)"
            elif days_left == 0:
                status = "EXPIRE NGAYON!"
            else:
                status = f"{days_left} araw na lang"

            item_txt = f"{name} ({code}) - {stock}pcs\nExpiry: {exp_str} -> {status}"
            lbl = Label(
                text=item_txt,
                size_hint_y=None,
                height=115,
                valign='middle',
                halign='left',
                font_size=28
            )
            lbl.bind(size=lbl.setter('text_size'))
            list_box.add_widget(lbl)

        sc.add_widget(list_box)
        box.add_widget(sc)

        nav_row = BoxLayout(spacing=8, size_hint_y=None, height=62)
        btn_up = Button(text="PATAAS ▲", font_size=24, background_color=(0.2, 0.5, 0.8, 1))
        btn_down = Button(text="PABABA ▼", font_size=24, background_color=(0.2, 0.5, 0.8, 1))
        btn_up.bind(on_press=lambda x: self._scroll_by(sc, 0.35))
        btn_down.bind(on_press=lambda x: self._scroll_by(sc, -0.35))
        nav_row.add_widget(btn_up)
        nav_row.add_widget(btn_down)
        box.add_widget(nav_row)

        box.add_widget(Label(text="Confirm: Type CODE o NAME para i-clear alert:", size_hint_y=None, height=40, font_size=24, bold=True))
        self.exp_confirm_input = TextInput(
            hint_text="Type CODE o NAME ng item",
            font_size=28,
            multiline=False,
            size_hint_y=None,
            height=74
        )
        self.exp_confirm_input.bind(on_text_validate=self.confirm_remove_expiry_item)
        box.add_widget(self.exp_confirm_input)

        self.exp_confirm_msg = Label(text=msg_text, size_hint_y=None, height=44, font_size=24)
        box.add_widget(self.exp_confirm_msg)

        btn_confirm = Button(
            text="CLEAR EXPIRY ALERT",
            font_size=26,
            size_hint_y=None,
            height=74,
            background_color=(0.8, 0.2, 0.2, 1)
        )
        btn_confirm.bind(on_press=self.confirm_remove_expiry_item)
        box.add_widget(btn_confirm)

        return box

    def confirm_remove_expiry_item(self, instance):
        q = self.exp_confirm_input.text.strip().lower()
        if not q:
            self.exp_confirm_msg.text = "Type muna ng CODE o NAME."
            return

        alerts = self.get_expiring_items(days_threshold=7)
        matched = [
            (code, name)
            for code, name, stock, exp_str, days_left in alerts
            if code.strip().lower() == q or name.strip().lower() == q
        ]

        if not matched:
            self.exp_confirm_msg.text = "Hindi tumugma sa expired/alert item."
            return

        for code, name in matched:
            self.cur.execute("UPDATE products SET expiry = NULL WHERE code = ?", (code,))
        self.conn.commit()

        cleared_names = ", ".join(name for _, name in matched)
        if self.expiry_popup:
            self.expiry_popup.dismiss()
        self.check_expiring_products(show_if_empty=True, msg_text=f"Na-clear na ang expiry alert: {cleared_names}")

    def check_expiring_products(self, show_if_empty=True, msg_text=""):
        content = self._build_expiry_content(show_if_empty=show_if_empty, msg_text=msg_text)
        if content is None:
            return
        self.expiry_popup = self.popup("ALARM: 1 WEEK EXPIRY WARNING", content)

    def show_expiry_alert(self, instance):
        self.check_expiring_products(show_if_empty=True)

    def popup(self, title, content):
        box = BoxLayout(orientation='vertical', padding=10, spacing=8)
        box.add_widget(content)
        close = Button(text='BALIK SA MENU', size_hint_y=None, height=76, font_size=26)
        box.add_widget(close)
        pop = Popup(title=title, title_size=26, content=box, size_hint=(0.95, 0.92))
        close.bind(on_press=pop.dismiss)
        pop.open()
        return pop

    def show_benta(self, x):
        box = BoxLayout(orientation='vertical', spacing=8)
        box.add_widget(Label(text='SCAN / TYPE BARCODE:', font_size=28, size_hint_y=0.07))
        self.scan = TextInput(hint_text='Scan dito - hal. coke o 480123', font_size=32, multiline=False, size_hint_y=0.095)
        self.scan.bind(on_text_validate=self.on_scan_enter)
        box.add_widget(self.scan)
        self.scan_info = Label(text='Scan mo muna product, lalabas presyo dito', font_size=28, size_hint_y=0.085, bold=True)
        box.add_widget(self.scan_info)
        box.add_widget(Label(text='PIRASO / ILAN PIRASO:', font_size=28, size_hint_y=0.07))
        self.qty_input = TextInput(text='', hint_text='Type piraso tapos Enter', font_size=32, input_filter='int', multiline=False, size_hint_y=0.095)
        self.qty_input.bind(on_text_validate=self.on_qty_enter)
        box.add_widget(self.qty_input)
        self.lbl = Label(text='Cart: Wala pa\nTotal: P0', font_size=34, size_hint_y=None, height=460, valign='top', halign='left')
        self.lbl.bind(size=self.lbl.setter('text_size'))
        sc = ScrollView(size_hint_y=0.38)
        sc.add_widget(self.lbl)
        box.add_widget(sc)
        box.add_widget(Label(text='BAYAD:', font_size=28, size_hint_y=0.065))
        self.bayad = TextInput(hint_text='Type BAYAD tapos Enter = TOTAL', font_size=32, input_filter='float', multiline=False, size_hint_y=0.095)
        self.bayad.bind(on_text_validate=self.do_bayaran)
        box.add_widget(self.bayad)
        self.sukli = Label(text='Sukli: P0', font_size=30, size_hint_y=0.065)
        box.add_widget(self.sukli)
        row = BoxLayout(spacing=6, size_hint_y=0.115)
        b1 = Button(text='TOTAL', font_size=26, background_color=(0, 0.7, 0, 1))
        b1.bind(on_press=self.do_bayaran)
        b2 = Button(text='CLEAR', font_size=26, background_color=(1, 0.2, 0.2, 1))
        b2.bind(on_press=self.do_clear)
        b3 = Button(text='PAYMENT', font_size=26, background_color=(0.9, 0.6, 0, 1))
        b3.bind(on_press=self.go_bayad)
        row.add_widget(b1)
        row.add_widget(b2)
        row.add_widget(b3)
        box.add_widget(row)
        self.popup('BENTA - SCAN + PIRASO + BAYAD', box)
        self.scan.focus = True
        self.update_cart_label()

    def go_bayad(self, x):
        self.bayad.focus = True

    def on_scan_enter(self, x):
        if self.paid:
            self.cart = {}
            self.total = 0
            self.paid = False
            self.bayad.text = ''
            self.sukli.text = 'Sukli: P0'
            self.update_cart_label()
        code = self.scan.text.strip()
        if code == "":
            if len(self.cart) > 0:
                self.bayad.focus = True
            return
        found = None
        for c, n, p, s, exp in self.get_products():
            if code == c or code.lower() in n.lower():
                found = (c, n, p, s, exp)
                break
        if found:
            c, n, p, s, exp = found
            self.pending_code = c
            self.pending_name = n
            self.pending_price = p
            self.scan_info.text = f'{n} - P{p:.0f} - Stock: {s}pcs'
            self.qty_input.text = ''
            self.qty_input.focus = True
        else:
            self.pending_code = ""
            self.pending_name = ""
            self.pending_price = 0
            self.scan_info.text = f'Walang nahanap: {code}'
            self.scan.text = ''
            self.scan.focus = True

    def on_qty_enter(self, x):
        if self.qty_input.text.strip() == "" and self.pending_code != "":
            self.bayad.focus = True
            return
        code = self.pending_code or self.scan.text.strip()
        if code == "":
            self.bayad.focus = True
            return
        try:
            qty = int(self.qty_input.text or 1)
        except ValueError:
            qty = 1
        if qty <= 0:
            qty = 1
        if self.pending_code == code and self.pending_name != "":
            self.add(self.pending_name, self.pending_price, code, qty)
        else:
            for c, n, p, s, exp in self.get_products():
                if code == c or code.lower() in n.lower():
                    self.add(n, p, c, qty)
                    break
            else:
                self.update_cart_label(f'Walang barcode: {code}')
        self.pending_code = ""
        self.pending_name = ""
        self.pending_price = 0
        self.scan_info.text = 'Scan mo ulit next product...'
        self.scan.text = ''
        self.qty_input.text = ''
        self.scan.focus = True

    def add(self, n, p, c, qty):
        if c in self.cart:
            self.cart[c][2] += qty
        else:
            self.cart[c] = [n, p, qty]
        self.calc_total()
        self.update_cart_label()

    def calc_total(self):
        self.total = sum(v[1] * v[2] for v in self.cart.values())

    def update_cart_label(self, extra=""):
        txt = "Cart:\n"
        for c, v in self.cart.items():
            sub = v[1] * v[2]
            txt += f"{v[0]} x{v[2]} - P{sub:.0f} (P{v[1]:.0f} each)\n"
        txt += f"\nTotal: P{self.total:.0f}"
        if extra:
            txt += f"\n{extra}"
        if self.paid:
            txt += "\n\nBAYAD NA! Salamat!"
        self.lbl.text = txt

    def do_bayaran(self, x):
        if len(self.cart) == 0:
            self.sukli.text = 'Wala pang laman Cart!'
            self.scan.focus = True
            return
        if self.paid:
            self.scan.focus = True
            return
        try:
            bayad = float(self.bayad.text)
        except ValueError:
            self.sukli.text = 'Type ka muna ng bayad!'
            self.bayad.focus = True
            return
        if bayad < self.total:
            self.sukli.text = 'Kulang bayad!'
            self.bayad.focus = True
            return
        sukli = bayad - self.total
        self.sukli.text = f'Sukli: P{sukli:.2f} - Salamat!'
        items = ", ".join([f"{v[0]} x{v[2]} P{v[1]*v[2]:.0f}" for c, v in self.cart.items()])
        self.cur.execute("INSERT INTO resibo (total,bayad,sukli,items) VALUES (?,?,?,?)", (self.total, bayad, sukli, items))
        for c, v in self.cart.items():
            self.cur.execute("UPDATE products SET stock=stock-? WHERE code=?", (v[2], c))
        self.conn.commit()
        self.paid = True
        txt = "Cart:\n"
        for c, v in self.cart.items():
            sub = v[1] * v[2]
            txt += f"{v[0]} x{v[2]} - P{sub:.0f}\n"
        txt += f"\nTotal: P{self.total:.0f}\nBayad: P{bayad:.0f}\nSukli: P{sukli:.2f}\n\nBAYAD NA! - Scan ka na ulit para sa bagong customer"
        self.lbl.text = txt
        self.scan.focus = True

    def do_clear(self, x):
        self.cart = {}
        self.total = 0
        self.paid = False
        self.bayad.text = ''
        self.sukli.text = 'Sukli: P0'
        self.pending_code = ""
        self.pending_name = ""
        self.pending_price = 0
        self.scan.text = ''
        self.qty_input.text = ''
        self.scan_info.text = 'Scan mo muna product, lalabas presyo dito'
        self.scan.focus = True
        self.update_cart_label()

    def show_add(self, x):
        sc = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation='vertical', spacing=8, size_hint_y=None, padding=(4, 4))
        box.bind(minimum_height=box.setter('height'))

        self.acode = TextInput(hint_text='Barcode / Code (pwede blangko)', multiline=False, size_hint_y=None, height=78, font_size=28)
        self.aname = TextInput(hint_text='Pangalan', multiline=False, size_hint_y=None, height=78, font_size=28)
        self.aprice = TextInput(hint_text='Presyo', input_filter='float', multiline=False, size_hint_y=None, height=78, font_size=28)
        self.astock = TextInput(hint_text='Stock', input_filter='int', multiline=False, size_hint_y=None, height=78, font_size=28)
        self.aexpiry = TextInput(hint_text='Expiry (YYYY-MM-DD)', multiline=False, size_hint_y=None, height=78, font_size=28)
        self.amsg = Label(text='', size_hint_y=None, height=48, font_size=24)
        save = Button(text='SAVE SA tindahan_bago.db', background_color=(0, 0.7, 0, 1), size_hint_y=None, height=82, font_size=26)
        save.bind(on_press=self.save_product)

        for w in [self.acode, self.aname, self.aprice, self.astock, self.aexpiry, self.amsg, save]:
            box.add_widget(w)

        sc.add_widget(box)
        self.popup('ADD PRODUCT', sc)

    def save_product(self, x):
        try:
            name = self.aname.text.strip()
            if not name:
                self.amsg.text = 'Kailangan may Pangalan'
                return
            code = self.acode.text.strip() or self.generate_auto_code(name)
            price = float(self.aprice.text)
            stock = int(self.astock.text or 0)
            expiry = self.aexpiry.text.strip()

            if expiry:
                datetime.strptime(expiry, "%Y-%m-%d")

            self.cur.execute(
                "INSERT OR REPLACE INTO products (code, name, price, stock, expiry) VALUES (?,?,?,?,?)",
                (code, name, price, stock, expiry or None)
            )
            self.conn.commit()
            self.amsg.text = f'Na-save: {name} ({code}) - P{price}'
            self.acode.text = ''
            self.aname.text = ''
            self.aprice.text = ''
            self.astock.text = ''
            self.aexpiry.text = ''
            self.check_expiring_products(show_if_empty=False)
        except ValueError:
            self.amsg.text = 'Mali! Numero sa Presyo/Stock at YYYY-MM-DD sa Expiry'

    def show_stock(self, x):
        rows = sorted(self.get_products(), key=lambda r: (r[1] or "").lower())
        box = BoxLayout(orientation='vertical', spacing=8, size_hint_y=None)
        box.height = 70 + len(rows) * 122
        box.add_widget(Label(text=f'Total: {len(rows)} products', size_hint_y=None, height=62, bold=True, font_size=38))
        for c, n, p, s, exp in rows:
            exp_txt = f" | Exp: {exp}" if exp else ""
            lbl = Label(
                text=f'{n}\nP{p} - {s}pcs - {c}{exp_txt}',
                size_hint_y=None,
                height=115,
                halign='left',
                valign='middle',
                font_size=34
            )
            lbl.bind(size=lbl.setter('text_size'))
            box.add_widget(lbl)
        sc = ScrollView()
        sc.add_widget(box)
        self.popup('TINGNAN STOCK - LAHAT', sc)

    def show_edit(self, instance):
        sc = ScrollView(do_scroll_x=False)
        layout = BoxLayout(orientation='vertical', padding=10, spacing=8, size_hint_y=None)
        layout.bind(minimum_height=layout.setter('height'))

        title_lbl = Label(text="EDIT PRODUCT", font_size=34, bold=True, size_hint_y=None, height=48)
        layout.add_widget(title_lbl)

        self.edit_search = TextInput(hint_text="Scan Barcode ukon Type Ngalan", multiline=False, size_hint_y=None, height=78, font_size=28)
        btn_hanap = Button(text="HANAPIN", size_hint_y=None, height=78, font_size=28, background_color=(0, 0.3, 0.5, 1))
        btn_hanap.bind(on_press=self.hanap_product_edit)

        self.edit_barcode = TextInput(hint_text="Barcode", multiline=False, size_hint_y=None, height=78, font_size=28)
        self.edit_ngalan = TextInput(hint_text="Ngalan", multiline=False, size_hint_y=None, height=78, font_size=28)
        self.edit_price = TextInput(hint_text="Price - pwede i-edit", multiline=False, size_hint_y=None, height=78, font_size=28)
        self.edit_quantity = TextInput(hint_text="Quantity - pwede i-edit", multiline=False, size_hint_y=None, height=78, font_size=28)
        self.edit_expiry = TextInput(hint_text="Expiry (YYYY-MM-DD) - pwede i-edit", multiline=False, size_hint_y=None, height=78, font_size=28)
        self.edit_msg = Label(text="", size_hint_y=None, height=48, font_size=24)

        for w in [
            self.edit_search, btn_hanap, self.edit_barcode,
            self.edit_ngalan, self.edit_price, self.edit_quantity,
            self.edit_expiry, self.edit_msg
        ]:
            layout.add_widget(w)

        btn_save = Button(text="SAVE EDIT", size_hint_y=None, height=82, font_size=28, background_color=(0, 0.6, 0, 1))
        btn_save.bind(on_press=self.save_edit)

        btn_back = Button(text="BALIK", size_hint_y=None, height=76, font_size=28, background_color=(0.5, 0.5, 0.5, 1))
        btn_back.bind(on_press=lambda x: self.edit_popup.dismiss())

        layout.add_widget(btn_save)
        layout.add_widget(btn_back)
        sc.add_widget(layout)

        self.edit_popup = Popup(title="Edit Product", title_size=26, content=sc, size_hint=(0.95, 0.92))
        self.edit_popup.open()

    def hanap_product_edit(self, instance):
        q = self.edit_search.text.strip()
        if not q:
            self.edit_msg.text = "Mag-type muna ng barcode o ngalan."
            return
        self.cur.execute("SELECT code, name, price, stock, expiry FROM products WHERE code=? OR LOWER(name) LIKE ?", (q, f"%{q.lower()}%"))
        row = self.cur.fetchone()
        if row:
            self.edit_barcode.text = str(row[0])
            self.edit_ngalan.text = str(row[1])
            self.edit_price.text = str(row[2])
            self.edit_quantity.text = str(row[3])
            self.edit_expiry.text = str(row[4] or "")
            self.edit_msg.text = "Nahanap! Pwede mo nang i-edit."
        else:
            self.edit_msg.text = "Walang nahanap na product."

    def save_edit(self, instance):
        try:
            name = self.edit_ngalan.text.strip()
            if not name:
                self.edit_msg.text = "Kailangan may Ngalan."
                return
            code = self.edit_barcode.text.strip() or self.generate_auto_code(name)
            price = float(self.edit_price.text)
            stock = int(self.edit_quantity.text or 0)
            expiry = self.edit_expiry.text.strip()
            if expiry:
                datetime.strptime(expiry, "%Y-%m-%d")
            self.cur.execute(
                "INSERT OR REPLACE INTO products (code, name, price, stock, expiry) VALUES (?,?,?,?,?)",
                (code, name, price, stock, expiry or None)
            )
            self.conn.commit()
            self.edit_msg.text = "Na-save ang pagbabago!"
        except ValueError:
            self.edit_msg.text = "Mali! Numero sa Price/Stock at YYYY-MM-DD sa Expiry."

    def show_return(self, x):
        box = BoxLayout(orientation='vertical', spacing=8)
        box.add_widget(Label(text='Type Barcode ng i-return:', font_size=26))
        self.ret_code = TextInput(hint_text='Barcode - hal. 480123', font_size=26, multiline=False)
        box.add_widget(self.ret_code)
        box.add_widget(Label(text='Ilan piraso i-return?', font_size=26))
        self.ret_qty = TextInput(text='1', font_size=26, input_filter='int', multiline=False)
        box.add_widget(self.ret_qty)
        self.ret_msg = Label(text='', font_size=24)
        box.add_widget(self.ret_msg)
        b = Button(text='IBALIK STOCK', font_size=26, background_color=(0.9, 0.5, 0, 1))
        b.bind(on_press=self.do_return)
        box.add_widget(b)
        self.popup('PALIT / RETURN', box)

    def do_return(self, x):
        code = self.ret_code.text.strip()
        try:
            q = int(self.ret_qty.text or 1)
        except ValueError:
            q = 1
        self.cur.execute("UPDATE products SET stock=stock+? WHERE code=?", (q, code))
        self.conn.commit()
        if self.cur.rowcount > 0:
            self.ret_msg.text = f'Naibalik na! +{q} stock'
        else:
            self.ret_msg.text = 'Walang ganyang barcode'
        self.ret_code.text = ''
        self.ret_qty.text = '1'

    def show_search(self, x):
        box = BoxLayout(orientation='vertical', spacing=8)
        self.sinput = TextInput(
            hint_text='Type NAME o CODE - hal. coke o 480123',
            font_size=34,
            multiline=False,
            size_hint_y=None,
            height=82
        )
        self.sinput.bind(on_text_validate=self.do_search)
        b = Button(text='HANAPIN', font_size=30, size_hint_y=None, height=78)
        b.bind(on_press=self.do_search)
        self.sres = Label(
            text='Type ka tapos Enter o HANAPIN',
            font_size=34,
            size_hint_y=None,
            height=520,
            valign='top',
            halign='left'
        )
        self.sres.bind(size=self.sres.setter('text_size'))
        box.add_widget(self.sinput)
        box.add_widget(b)
        sc = ScrollView()
        sc.add_widget(self.sres)
        box.add_widget(sc)
        self.popup('SEARCH - NAME o CODE', box)
        self.sinput.focus = True

    def do_search(self, x):
        q = self.sinput.text.strip().lower()
        if q == "":
            self.sres.text = 'Type ka muna ng NAME o CODE'
            return
        self.cur.execute("SELECT code,name,price,stock,expiry FROM products WHERE LOWER(name) LIKE ? OR LOWER(code) LIKE ?", ('%' + q + '%', '%' + q + '%'))
        rows = self.cur.fetchall()
        if not rows:
            self.sres.text = 'Walang nahanap'
            return
        txt = ""
        for c, n, p, s, exp in rows:
            exp_txt = f" | Exp: {exp}" if exp else ""
            txt += f"{n}\nCode: {c} - P{p} - {s}pcs{exp_txt}\n\n"
        self.sres.height = max(520, len(rows) * 150)
        self.sres.text = txt

    def show_delete(self, x):
        box = BoxLayout(orientation='vertical', spacing=8)
        box.add_widget(Label(text='Type CODE o NAME ng buburahin:', font_size=26))
        self.del_input = TextInput(hint_text='hal. 480123 o tanduay', font_size=26, multiline=False)
        box.add_widget(self.del_input)
        self.del_msg = Label(text='', font_size=24)
        box.add_widget(self.del_msg)
        b = Button(text='BURAHIN', font_size=26, background_color=(1, 0.2, 0.2, 1))
        b.bind(on_press=self.do_delete)
        box.add_widget(b)
        self.popup('DELETE PRODUCT', box)

    def do_delete(self, x):
        q = self.del_input.text.strip()
        if q == "":
            self.del_msg.text = 'Type ka muna ng CODE o NAME'
            return
        self.cur.execute("DELETE FROM products WHERE code=? OR LOWER(name)=?", (q, q.lower()))
        self.conn.commit()
        if self.cur.rowcount > 0:
            self.del_msg.text = f'Nabura na: {q}'
        else:
            self.del_msg.text = f'Walang nahanap: {q}'
        self.del_input.text = ''


if __name__ == '__main__':
    POSApp().run()