from time import monotonic

from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle, RoundedRectangle

from database.db import (
    get_todays_bills, search_todays_bills,
    get_bill_details, get_settings, delete_bill, set_bill_paid
)
from receipt import generate_receipt

# ─── 公共颜色常量 ──────────────────────────────────────────────────────────────

BG     = (0.08, 0.08, 0.10, 1)
CARD   = (0.12, 0.13, 0.16, 1)
ACCENT = (0.12, 0.33, 0.55, 1)
GREEN  = (0.16, 0.65, 0.27, 1)
DANGER = (0.86, 0.20, 0.21, 1)
ORANGE = (0.85, 0.45, 0.08, 1)
TEXT   = (0.95, 0.95, 0.95, 1)
SUBTEXT= (0.65, 0.65, 0.70, 1)


class RoundedButton(Button):
    def __init__(self, bg_color=ACCENT, radius=8, **kwargs):
        self.bg_color = bg_color
        self.radius = radius
        super().__init__(
            background_normal='',
            background_color=(0,0,0,0),
            color=TEXT,
            font_size=dp(14),
            bold=True,
            size_hint_y=None,
            height=dp(46),
            **kwargs
        )
        with self.canvas.before:
            Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(self.radius)])
        self.bind(pos=self._update_rect, size=self._update_rect)
        
    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


def styled_btn(text, bg=ACCENT, **kw):
    return RoundedButton(text=text, bg_color=bg, **kw)


def show_popup(title, message):
    content = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(10))
    content.add_widget(Label(
        text=message, color=TEXT, font_size=dp(13),
        halign='center', size_hint_y=None, height=dp(80)
    ))
    btn = styled_btn('确定', bg=ACCENT)
    content.add_widget(btn)
    p = Popup(title=title, content=content,
              size_hint=(0.85, None), height=dp(200),
              background_color=CARD, title_color=TEXT,
              separator_color=ACCENT)
    btn.bind(on_press=p.dismiss)
    p.open()


# ─── 账单行控件 ────────────────────────────────────────────────────────────────

class BillRow(BoxLayout):
    """单条账单行：左侧显示账单信息（点击/双击查看详情），右侧为【已收款】按钮（仅未收账单显示）。"""

    DOUBLE_TAP_SECONDS = 0.30

    def __init__(self, bill, on_tap, on_pay=None, **kwargs):
        super().__init__(
            orientation='horizontal',
            size_hint_y=None, height=dp(62),
            spacing=dp(6),
            **kwargs
        )
        self.bill = bill
        self._on_tap = on_tap
        self._on_pay = on_pay
        self._last_press = 0.0
        self._pending_ev = None

        paid = bool(bill.get('paid'))
        if paid:
            status_text = '[color=4cd964]已收[/color]'
        else:
            status_text = '[color=ff9f0a]未收[/color]'
        text = (
            f"[b]#{bill['bill_id']}[/b]  {bill['customer_name']}\n"
            f"[color=aaaaaa]{bill['bill_time']}[/color]  "
            f"[color=4d9ee0]¥{bill['total_amount']:.2f}[/color]  {status_text}"
        )
        with self.canvas.before:
            Color(*CARD)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self._update_rect, size=self._update_rect)

        self.body = Button(
            text=text, markup=True,
            background_normal='', background_color=(0, 0, 0, 0),
            color=TEXT, font_size=dp(13),
            halign='left', valign='middle',
            size_hint=(1, 1)
        )
        self.body.bind(size=self._sync_body_text_size)
        self.body.bind(on_press=self._handle_press)
        self.add_widget(self.body)

        # 已收款的账单不再显示【已收款】按钮（行内状态已显示“已收”）
        if not paid:
            btn_pay = styled_btn('已收款', bg=GREEN, size_hint_x=None, width=dp(84))
            btn_pay.font_size = dp(13)
            btn_pay.height = dp(38)
            btn_pay.pos_hint = {'center_y': 0.5}
            btn_pay.bind(on_press=self._handle_pay)
            self.add_widget(btn_pay)

    def cancel_pending(self):
        """取消尚未触发的单击事件（离开页面或列表刷新时调用）。"""
        if self._pending_ev is not None:
            self._pending_ev.cancel()
            self._pending_ev = None
        self._last_press = 0.0

    def _sync_body_text_size(self, instance, size):
        instance.text_size = (size[0], size[1])

    def _handle_press(self, *args):
        # 单击 / 双击：单击 0.3 秒后打开详情；若 0.3 秒内再次点击（双击），立即打开详情。
        # 这样双击不会被第一次点击弹出的弹窗吞掉第二次触摸，保证“双击仍展示详情”。
        now = monotonic()
        if self._pending_ev is not None and (now - self._last_press) <= self.DOUBLE_TAP_SECONDS:
            self._pending_ev.cancel()
            self._pending_ev = None
            self._last_press = 0.0
            if self._on_tap:
                self._on_tap(self.bill, True)
            return
        if self._pending_ev is not None:
            self._pending_ev.cancel()
        self._last_press = now
        self._pending_ev = Clock.schedule_once(self._fire_single_tap, self.DOUBLE_TAP_SECONDS)

    def _fire_single_tap(self, dt):
        self._pending_ev = None
        self._last_press = 0.0
        if self._on_tap:
            self._on_tap(self.bill, False)

    def _handle_pay(self, *args):
        if self._on_pay:
            self._on_pay(self.bill)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


# ─── 历史记录页 ────────────────────────────────────────────────────────────────

class HistoryScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(8))
        with root.canvas.before:
            Color(*BG)
            self._bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(
            pos=lambda i, v: setattr(self._bg, 'pos', v),
            size=lambda i, v: setattr(self._bg, 'size', v)
        )

        # 标题
        root.add_widget(Label(
            text="[b]今日销售历史[/b]", markup=True,
            font_size=dp(20), color=ACCENT,
            size_hint_y=None, height=dp(46), halign='left'
        ))

        # 搜索栏
        self.search_inp = TextInput(
            hint_text='按账单号或顾客姓名搜索…',
            background_color=(0.18, 0.19, 0.23, 1),
            foreground_color=TEXT, hint_text_color=SUBTEXT,
            cursor_color=TEXT, font_size=dp(14),
            size_hint_y=None, height=dp(46),
            padding=[dp(10), dp(10)], multiline=False
        )
        self.search_inp.bind(text=self._on_search)
        root.add_widget(self.search_inp)

        # 账单列表
        scroll = ScrollView()
        self.bill_list = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.bill_list.bind(minimum_height=self.bill_list.setter('height'))
        scroll.add_widget(self.bill_list)
        root.add_widget(scroll)

        # 合计栏
        self.total_label = Label(
            text="今日销售总额：¥0.00",
            font_size=dp(16), bold=True, color=ACCENT,
            size_hint_y=None, height=dp(44)
        )
        root.add_widget(self.total_label)

        self._detail_popup = None
        self.add_widget(root)

    def on_enter(self):
        self.refresh_data()

    def on_leave(self):
        # 离开页面时取消尚未触发的单击事件，避免弹窗出现在别的页面上
        self._cancel_pending_taps()

    def _cancel_pending_taps(self):
        for child in self.bill_list.children:
            if hasattr(child, 'cancel_pending'):
                child.cancel_pending()

    def refresh_data(self):
        self.search_inp.text = ''
        self._load_bills()

    def _on_pay_bill(self, bill):
        ok, msg = set_bill_paid(bill['bill_id'], 1)
        if not ok:
            show_popup('错误', msg)
            return
        self._load_bills()
        show_popup('已收款', f"账单 #{bill['bill_id']} 已标记为已收款。")

    def _load_bills(self, data=None):
        self._cancel_pending_taps()
        self.bill_list.clear_widgets()
        bills = data if data is not None else get_todays_bills()

        if not bills:
            self.bill_list.add_widget(Label(
                text='今天还没有账单记录。',
                color=SUBTEXT, font_size=dp(14),
                size_hint_y=None, height=dp(60)
            ))
            self.total_label.text = "今日销售总额：¥0.00"
            return

        total = 0.0
        for bill in bills:
            row = BillRow(bill, on_tap=self._on_bill_tap, on_pay=self._on_pay_bill)
            self.bill_list.add_widget(row)
            total += float(bill['total_amount'])

        self.total_label.text = f"今日销售总额：¥{total:.2f}"

    def _on_search(self, instance, text):
        if text.strip():
            self._load_bills(search_todays_bills(text))
        else:
            self._load_bills()

    def _on_bill_tap(self, bill, is_double=False):
        # 单击 / 双击账单行：打开详情弹窗（双击时立即弹出，不会被第一次单击的弹窗吞掉）
        if self.manager and self.manager.current != self.name:
            return
        details = get_bill_details(bill['bill_id'])
        if not details:
            show_popup('错误', '未找到账单详情。')
            return
        self._show_details_popup(details)

    def _show_details_popup(self, details):
        info  = details['info']
        items = details['items']

        # 可滚动内容
        scroll = ScrollView()
        content_grid = GridLayout(cols=1, spacing=dp(6),
                                  size_hint_y=None, padding=dp(12))
        content_grid.bind(minimum_height=content_grid.setter('height'))

        def row_lbl(txt, size=13, bold=False, color=TEXT, height=None):
            lbl = Label(
                text=f'[b]{txt}[/b]' if bold else txt,
                markup=bold, color=color,
                font_size=dp(size), halign='left', valign='middle',
                size_hint_y=None, height=dp(height) if height else dp(28)
            )
            lbl.bind(size=lbl.setter('text_size'))
            return lbl

        content_grid.add_widget(row_lbl(f"账单 #{info['bill_id']}", size=16, bold=True, color=ACCENT))
        # 收款状态
        if bool(info.get('paid')):
            content_grid.add_widget(row_lbl("状态：已收", color=GREEN, bold=True))
        else:
            content_grid.add_widget(row_lbl("状态：未收", color=(1.0, 0.60, 0.10, 1), bold=True))
        content_grid.add_widget(row_lbl(f"日期：{info['bill_date']}  |  时间：{info['bill_time']}"))
        content_grid.add_widget(row_lbl(f"顾客：{info['customer_name']}", bold=True))
        if info.get('phone'):
            content_grid.add_widget(row_lbl(f"手机：{info['phone']}"))
        if info.get('address'):
            content_grid.add_widget(row_lbl(f"地址：{info['address']}"))

        # 分隔线
        content_grid.add_widget(Label(
            text='─' * 32, color=SUBTEXT,
            font_size=dp(11), size_hint_y=None, height=dp(20)
        ))

        # 明细
        for i, it in enumerate(items, 1):
            note = (it.get('note') or '').strip()
            line = f"{i}. {it['item_name']}  ¥{it['price']:.0f} × {it['quantity']} = ¥{it['subtotal']:.0f}"
            if note:
                line += f"\n     备注：{note}"
            content_grid.add_widget(row_lbl(
                line, color=(1.0, 0.75, 0.30, 1) if note else TEXT,
                height=52 if note else 28
            ))

        content_grid.add_widget(Label(
            text='─' * 32, color=SUBTEXT,
            font_size=dp(11), size_hint_y=None, height=dp(20)
        ))
        
        if float(info.get('delivery_charge', 0)) > 0 or float(info.get('service_charge', 0)) > 0:
            content_grid.add_widget(row_lbl(f"小计：¥{info.get('subtotal_amount', 0):.2f}", bold=True))
            if float(info.get('delivery_charge', 0)) > 0:
                content_grid.add_widget(row_lbl(f"配送费：¥{info.get('delivery_charge', 0):.2f}"))
            if float(info.get('service_charge', 0)) > 0:
                content_grid.add_widget(row_lbl(f"服务费：¥{info.get('service_charge', 0):.2f}"))
                
        content_grid.add_widget(row_lbl(
            f"总计：¥{info['total_amount']:.2f}",
            size=16, bold=True, color=ACCENT
        ))
        scroll.add_widget(content_grid)

        # 弹窗外层
        outer = BoxLayout(orientation='vertical', spacing=dp(8), padding=(0, 0, 0, dp(8)))
        outer.add_widget(scroll)

        btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6),
                            padding=(dp(8), 0))
        # 小票补打功能暂时停用（需要时取消注释即可恢复）
        # btn_reprint = styled_btn('[font=EmojiFont]🖨[/font] 补打', bg=GREEN, markup=True)
        btn_edit     = styled_btn('修改', bg=ACCENT)
        btn_delete   = styled_btn('删除', bg=DANGER)
        btn_close    = styled_btn('关闭', bg=(0.35, 0.35, 0.40, 1))
        # btn_row.add_widget(btn_reprint)
        btn_row.add_widget(btn_edit)
        btn_row.add_widget(btn_delete)
        btn_row.add_widget(btn_close)
        outer.add_widget(btn_row)

        popup = Popup(
            title=f"账单详情 — #{info['bill_id']}",
            content=outer,
            size_hint=(0.92, 0.80),
            background_color=CARD,
            title_color=TEXT,
            separator_color=ACCENT
        )

        # 小票补打功能暂时停用：生成 PDF 小票的代码先保留，恢复时取消注释并绑定按钮即可
        # def do_reprint(*_):
        #     settings = get_settings()
        #     cust_info = {
        #         'customer_name': info['customer_name'],
        #         'phone': info.get('phone', ''),
        #         'address': info.get('address', '')
        #     }
        #     try:
        #         filepath = generate_receipt(
        #             info['bill_id'], info['bill_date'], info['bill_time'],
        #             cust_info, items, info.get('subtotal_amount', info['total_amount']),
        #             info['total_amount'], settings,
        #             delivery_charge=info.get('delivery_charge', 0),
        #             service_charge=info.get('service_charge', 0)
        #         )
        #         popup.dismiss()
        #         show_popup('小票已保存', f'小票已保存至：\n{filepath}')
        #     except Exception as e:
        #         show_popup('错误', f'生成小票失败：\n{e}')

        def do_edit(*_):
            from kivy.app import App
            app = App.get_running_app()
            if not app or not app.sm.has_screen('billing'):
                show_popup('错误', '收银页尚未就绪，请稍后再试。')
                return
            billing = app.sm.get_screen('billing')
            popup.dismiss()
            if billing.load_bill_for_edit(info['bill_id']):
                app.sm.current = 'billing'
                show_popup('修改账单', f'账单 #{info["bill_id"]} 已载入收银页，\n修改后点击“保存修改”即可保存。')

        def do_delete(*_):
            # 删除前二次确认
            c = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(10))
            c.add_widget(Label(
                text=f"确定删除账单 #{info['bill_id']}（{info['customer_name']}，¥{info['total_amount']:.2f}）？\n删除后无法恢复。",
                color=TEXT, font_size=dp(13), halign='center', valign='middle',
                size_hint_y=None, height=dp(60)
            ))
            b_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            b_yes = styled_btn('确认删除', bg=DANGER)
            b_no  = styled_btn('取消', bg=(0.35, 0.35, 0.40, 1))
            b_row.add_widget(b_yes)
            b_row.add_widget(b_no)
            c.add_widget(b_row)
            confirm = Popup(title='确认删除', content=c, size_hint=(0.85, None), height=dp(200),
                            background_color=CARD, title_color=TEXT, separator_color=DANGER)

            def do_confirm(*_):
                ok, msg = delete_bill(info['bill_id'])
                confirm.dismiss()
                if ok:
                    popup.dismiss()
                    self._load_bills()
                    show_popup('已删除', msg)
                else:
                    show_popup('错误', msg)

            b_yes.bind(on_press=do_confirm)
            b_no.bind(on_press=confirm.dismiss)
            confirm.open()

        # btn_reprint.bind(on_press=do_reprint)   # 小票补打暂时停用
        btn_edit.bind(on_press=do_edit)
        btn_delete.bind(on_press=do_delete)
        btn_close.bind(on_press=popup.dismiss)
        if self._detail_popup is not None and self._detail_popup is not popup:
            try:
                self._detail_popup.dismiss()
            except Exception:
                pass
        self._detail_popup = popup

        def _clear_detail_popup(*_):
            if self._detail_popup is popup:
                self._detail_popup = None

        popup.bind(on_dismiss=_clear_detail_popup)
        popup.open()
