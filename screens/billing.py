from kivy.uix.screenmanager import Screen
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.relativelayout import RelativeLayout
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line

import os
from database.db import get_menu_items, get_settings, save_bill, get_bill_details, update_bill
from receipt import generate_receipt
import printer

# ─── 颜色与样式常量 ────────────────────────────────────────────────────────────

BG       = (0.08, 0.08, 0.10, 1)
CARD     = (0.12, 0.13, 0.16, 1)
ACCENT   = (0.12, 0.33, 0.55, 1)      # 蓝色
ACCENT2  = (0.16, 0.65, 0.27, 1)      # 绿色
DANGER   = (0.86, 0.20, 0.21, 1)      # 红色
TEXT     = (0.95, 0.95, 0.95, 1)
SUBTEXT  = (0.65, 0.65, 0.70, 1)
PURPLE   = (0.44, 0.25, 0.55, 1)      # 紫色
ORANGE   = (0.85, 0.45, 0.08, 1)      # 橙色
ROW_BG   = (0.16, 0.17, 0.20, 1)      # 明细行的浅色卡片背景


class RoundedButton(Button):
    def __init__(self, bg_color=ACCENT, radius=8, **kwargs):
        self.bg_color = bg_color
        self.radius = radius
        defaults = {
            'background_normal': '',
            'background_color': (0, 0, 0, 0),
            'color': TEXT,
            'font_size': dp(14),
            'bold': True,
            'size_hint_y': None,
            'height': dp(46)
        }
        defaults.update(kwargs)
        super().__init__(**defaults)
        with self.canvas.before:
            Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(self.radius)])
        self.bind(pos=self._update_rect, size=self._update_rect)
        self.bind(state=self._on_state)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size

    def _on_state(self, instance, state):
        self.canvas.before.clear()
        with self.canvas.before:
            if state == 'down':
                Color(self.bg_color[0] * 0.8, self.bg_color[1] * 0.8, self.bg_color[2] * 0.8, self.bg_color[3])
            else:
                Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(self.radius)])


def styled_btn(text, bg=ACCENT, **kw):
    return RoundedButton(text=text, bg_color=bg, **kw)


def styled_input(hint='', **kw):
    return TextInput(
        hint_text=hint,
        background_color=(0.18, 0.19, 0.23, 1),
        foreground_color=TEXT,
        hint_text_color=SUBTEXT,
        cursor_color=TEXT,
        font_size=dp(14),
        size_hint_y=None,
        height=dp(40),
        padding=[dp(10), dp(10)],
        multiline=False,
        **kw
    )


def styled_small_input(hint='', **kw):
    return TextInput(
        hint_text=hint,
        background_color=(0.18, 0.19, 0.23, 1),
        foreground_color=TEXT,
        hint_text_color=SUBTEXT,
        cursor_color=TEXT,
        font_size=dp(12),
        size_hint_y=None,
        height=dp(28),
        padding=[dp(6), dp(4)],
        multiline=False,
        **kw
    )


def show_popup(title, message):
    content = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
    content.add_widget(Label(
        text=message, color=TEXT, font_size=dp(14),
        size_hint_y=None, height=dp(80), halign='center'
    ))
    btn = styled_btn('确定', bg=ACCENT)
    content.add_widget(btn)
    p = Popup(
        title=title,
        content=content,
        size_hint=(0.85, None),
        height=dp(200),
        background_color=CARD,
        title_color=TEXT,
        separator_color=ACCENT
    )
    btn.bind(on_press=p.dismiss)
    p.open()


# ─── 订单明细行控件 ─────────────────────────────────────────────────────────────

class OrderItemRow(BoxLayout):
    def __init__(self, item_data, on_qty_change, on_remove, on_note_edit=None, **kwargs):
        super().__init__(orientation='horizontal', size_hint_y=None,
                         height=dp(56), spacing=dp(6), **kwargs)
        self.item_data = item_data
        if on_note_edit is None:
            on_note_edit = lambda *_: None

        with self.canvas.before:
            Color(*ROW_BG)
            self._bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
        self.bind(pos=self._update_bg, size=self._update_bg)

        text_box = BoxLayout(orientation='vertical', size_hint_x=0.40, padding=[dp(6), dp(2)], spacing=0)

        # 第一行：菜品备注（有备注时显示）+ 备注按钮
        top_row = BoxLayout(orientation='horizontal', size_hint_y=0.45, spacing=dp(2))
        note = (item_data.get('note') or '').strip()
        if note:
            self.note_lbl = Label(
                text=note, font_size=dp(10), color=(1.0, 0.75, 0.30, 1),
                halign='left', valign='middle', shorten=True, shorten_from='right'
            )
            self.note_lbl.bind(size=self.note_lbl.setter('text_size'))
            top_row.add_widget(self.note_lbl)

        # 备注按钮：点击弹出输入框，填写后显示在菜名上方并随小票打印
        btn_note = RoundedButton(
            text='改备注' if note else '备注',
            bg_color=CARD, radius=4, size_hint_x=None, width=dp(40), height=dp(22),
            pos_hint={'center_y': 0.5}, font_size=dp(10), bold=False, color=SUBTEXT
        )
        btn_note.bind(on_press=lambda *_: on_note_edit(item_data))
        top_row.add_widget(btn_note)
        text_box.add_widget(top_row)

        # 第二行：菜品名称（超长截断显示；不再显示单价）
        name_lbl = Label(
            text=item_data['item_name'], font_size=dp(13), bold=True, color=TEXT,
            halign='left', valign='middle', size_hint_y=0.55,
            shorten=True, shorten_from='right'
        )
        name_lbl.bind(size=name_lbl.setter('text_size'))
        text_box.add_widget(name_lbl)
        self.add_widget(text_box)

        qty_box = BoxLayout(orientation='horizontal', size_hint_x=0.25, spacing=dp(4), padding=[0, dp(12)])

        btn_minus = RoundedButton(
            text='-', bg_color=CARD, radius=4, size_hint_x=0.3, height=dp(32),
            font_size=dp(18), bold=True
        )
        btn_minus.bind(on_press=lambda *_: on_qty_change(item_data, -1))

        self.qty_lbl = Label(
            text=str(item_data['quantity']), font_size=dp(12), bold=True, color=TEXT,
            halign='center', valign='middle', size_hint_x=0.4
        )

        btn_plus = RoundedButton(
            text='+', bg_color=ACCENT, radius=4, size_hint_x=0.3, height=dp(32),
            font_size=dp(18), bold=True
        )
        btn_plus.bind(on_press=lambda *_: on_qty_change(item_data, 1))

        qty_box.add_widget(btn_minus)
        qty_box.add_widget(self.qty_lbl)
        qty_box.add_widget(btn_plus)
        self.add_widget(qty_box)

        subtotal_lbl = Label(
            text=f"¥{item_data['subtotal']:.0f}", font_size=dp(13), bold=True,
            color=ACCENT, halign='right', valign='middle', size_hint_x=0.2
        )
        subtotal_lbl.bind(size=subtotal_lbl.setter('text_size'))
        self.add_widget(subtotal_lbl)

        btn_del = RoundedButton(
            text='[font=EmojiFont]✕[/font]', markup=True, bg_color=DANGER, radius=6, size_hint_x=None, width=dp(32),
            height=dp(32), pos_hint={'center_y': 0.5}, font_size=dp(12), bold=True
        )
        btn_del.bind(on_press=lambda *_: on_remove(item_data))
        self.add_widget(btn_del)

    def _update_bg(self, instance, value):
        self._bg_rect.pos = instance.pos
        self._bg_rect.size = instance.size


# ─── 菜单菜品磁贴 ──────────────────────────────────────────────────────────────

class MenuTile(Button):
    def __init__(self, item, on_tap, **kwargs):
        super().__init__(
            text=f"[b]{item['item_name']}[/b]\n[size=11]¥{item['price']:.0f}[/size]",
            markup=True,
            background_normal='',
            background_color=(0, 0, 0, 0),
            color=TEXT,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(66),
            halign='center',
            valign='middle',
            shorten=True,
            shorten_from='right',
            **kwargs
        )
        self.item = item
        self.bind(size=self.setter('text_size'))
        with self.canvas.before:
            Color(*CARD)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=self._update_rect, size=self._update_rect, on_press=lambda *_: on_tap(item))
        self.bind(state=self._on_state)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size

    def _on_state(self, instance, state):
        self.canvas.before.clear()
        with self.canvas.before:
            if state == 'down':
                Color(CARD[0] * 1.3, CARD[1] * 1.3, CARD[2] * 1.3, CARD[3])
            else:
                Color(*CARD)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])


# ─── 收银页 ────────────────────────────────────────────────────────────────────

class BillingScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_items = []
        self.subtotal_amount = 0.0
        self.grand_total = 0.0
        self.menu_data = []
        self.settings = {}
        # 正在修改的历史账单编号；None 表示新建账单
        self.editing_bill_id = None
        self.editing_bill_date = None
        self.editing_bill_time = None

        # ── 根布局 ────────────────────────────────────────────────────────────
        # 根布局从上到下依次添加 4 层：
        #   1. header_card   (size_hint_y=None) —— 餐厅名称
        #   2. body          (size_hint_y=1)    —— 可滚动的菜单 + 订单列表
        #   3. summary_row   (size_hint_y=None) —— 金额汇总，始终可见
        #   4. btn_row       (size_hint_y=None) —— 操作按钮，始终可见
        #
        # Kivy 先为固定高度（size_hint_y=None）的子控件分配空间，
        # 再把剩余空间全部分配给 size_hint_y=1 的子控件。
        # 这保证第 3、4 层永远不会被挤出屏幕。
        root = BoxLayout(orientation='vertical', padding=[dp(8), dp(6)], spacing=dp(6))
        with root.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_bg, size=self._update_bg)

        # ── 第 1 层：顶部标题栏 ────────────────────────────────────────────────
        header_card = BoxLayout(orientation='horizontal', padding=[dp(12), dp(8)],
                                size_hint_y=None, height=dp(50))
        with header_card.canvas.before:
            Color(*CARD)
            self.header_bg = RoundedRectangle(pos=header_card.pos, size=header_card.size, radius=[dp(8)])
        header_card.bind(pos=lambda i, v: setattr(self.header_bg, 'pos', v),
                         size=lambda i, v: setattr(self.header_bg, 'size', v))

        self.title_label = Label(
            text='[b]点餐收银[/b]', markup=True,
            font_size=dp(18), color=ACCENT, halign='left', valign='middle'
        )
        self.title_label.bind(size=self.title_label.setter('text_size'))
        header_card.add_widget(self.title_label)

        lbl_billing_indicator = Label(
            text='收银', font_size=dp(14), bold=True, color=TEXT,
            halign='right', valign='middle', size_hint_x=None, width=dp(80)
        )
        lbl_billing_indicator.bind(size=lbl_billing_indicator.setter('text_size'))
        header_card.add_widget(lbl_billing_indicator)
        root.add_widget(header_card)

        # ── 主体：左面板（50%）+ 右面板（50%）────────────────────────────────
        body = BoxLayout(orientation='horizontal', spacing=dp(8), size_hint_y=1)

        # ══════════════════════════════════════════════════════════════════════
        # 左面板（50%）—— 顾客信息与菜单
        # ══════════════════════════════════════════════════════════════════════
        left_panel = BoxLayout(orientation='vertical', size_hint_x=0.5, spacing=dp(6))

        # ── 1. 顾客信息（可折叠；只保留顾客姓名/桌号一个输入框）────────────
        cust_box = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(4))
        cust_box.bind(minimum_height=cust_box.setter('height'))
        with cust_box.canvas.before:
            Color(*CARD)
            self.cust_bg = RoundedRectangle(pos=cust_box.pos, size=cust_box.size, radius=[dp(8)])
        cust_box.bind(pos=lambda i, v: setattr(self.cust_bg, 'pos', v),
                      size=lambda i, v: setattr(self.cust_bg, 'size', v))

        cust_header = BoxLayout(size_hint_y=None, height=dp(36), padding=[dp(8), 0])
        self.title_cust = Label(
            text='[b]顾客信息[/b]（散客）', markup=True,
            font_size=dp(12), color=TEXT, halign='left', valign='middle',
            shorten=True, shorten_from='right'
        )
        self.title_cust.bind(size=self.title_cust.setter('text_size'))
        self.btn_toggle_cust = Button(
            text='展开', size_hint_x=None, width=dp(55),
            background_normal='', background_color=(0, 0, 0, 0), color=ACCENT,
            font_size=dp(11), bold=True
        )
        self.btn_toggle_cust.bind(on_press=self.toggle_customer_info)
        cust_header.add_widget(self.title_cust)
        cust_header.add_widget(self.btn_toggle_cust)
        cust_box.add_widget(cust_header)

        self.cust_inputs = GridLayout(cols=1, size_hint_y=None, spacing=dp(4), padding=[dp(8), dp(4)])
        self.cust_inputs.bind(minimum_height=self.cust_inputs.setter('height'))
        # 只保留一个输入框：顾客姓名（实际当桌号用，如“9号桌”）
        self.inp_name    = styled_input('顾客姓名 / 桌号')
        self.cust_inputs.add_widget(self.inp_name)
        # 默认即为展开的输入框形式（显示“顾客姓名 / 桌号”输入框）
        # self.cust_inputs.height = 0
        # self.cust_inputs.opacity = 0
        # self.cust_inputs.disabled = True
        self.cust_inputs.height = dp(48)
        self.cust_inputs.opacity = 1
        self.cust_inputs.disabled = False
        self.btn_toggle_cust.text = '收起'
        self.title_cust.text = '[b]顾客信息[/b]'
        cust_box.add_widget(self.cust_inputs)
        left_panel.add_widget(cust_box)

        # ── 2. 菜单标题与搜索 ─────────────────────────────────────────────
        menu_header = BoxLayout(size_hint_y=None, height=dp(36), padding=[dp(8), 0])
        with menu_header.canvas.before:
            Color(*CARD)
            self._menu_hdr_bg = RoundedRectangle(pos=menu_header.pos, size=menu_header.size, radius=[dp(8)])
        menu_header.bind(pos=lambda i, v: setattr(self._menu_hdr_bg, 'pos', v),
                         size=lambda i, v: setattr(self._menu_hdr_bg, 'size', v))
        
        lbl_menu = Label(
            text='[b]菜单菜品[/b]', markup=True,
            font_size=dp(12), color=TEXT, halign='left', valign='middle'
        )
        lbl_menu.bind(size=lbl_menu.setter('text_size'))
        
        self.lbl_total_items = Label(
            text='菜品总数：0', font_size=dp(11), color=SUBTEXT,
            size_hint_x=None, width=dp(100), halign='right', valign='middle'
        )
        self.lbl_total_items.bind(size=self.lbl_total_items.setter('text_size'))
        
        menu_header.add_widget(lbl_menu)
        menu_header.add_widget(self.lbl_total_items)
        left_panel.add_widget(menu_header)

        self.menu_search = styled_input('搜索菜单...')
        self.menu_search.bind(text=self._on_menu_search_change)
        left_panel.add_widget(self.menu_search)

        # ── 3. 菜单网格（占满剩余高度）──────────────────────────────────────
        menu_scroll = ScrollView(size_hint_y=1)
        self.menu_grid = GridLayout(cols=1, spacing=dp(6), size_hint_y=None)
        self.menu_grid.bind(minimum_height=self.menu_grid.setter('height'))
        self.menu_grid.bind(width=self._on_grid_width)
        menu_scroll.add_widget(self.menu_grid)
        left_panel.add_widget(menu_scroll)
        
        body.add_widget(left_panel)

        # ══════════════════════════════════════════════════════════════════════
        # 右面板（50%）—— 当前订单、汇总与操作按钮
        # ══════════════════════════════════════════════════════════════════════
        order_panel = BoxLayout(orientation='vertical', size_hint_x=0.5, spacing=dp(6))
        
        # ── 1. 当前订单列表（可滚动）───────────────────────────────────────
        order_panel.add_widget(Label(
            text='[b]当前订单[/b]', markup=True,
            font_size=dp(13), color=ACCENT,
            size_hint_y=None, height=dp(20), halign='center'
        ))

        self.order_scroll = ScrollView(size_hint_y=1)
        self.order_list = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.order_list.bind(minimum_height=self.order_list.setter('height'))
        self.order_scroll.add_widget(self.order_list)
        order_panel.add_widget(self.order_scroll)

        # ── 2. 订单汇总卡片 ─────────────────────────────────────────────────
        self.summary_card = BoxLayout(
            orientation='vertical',
            padding=[dp(8), dp(6)], spacing=dp(4),
            size_hint_y=None, height=dp(130)
        )
        with self.summary_card.canvas.before:
            Color(*CARD)
            self.summary_bg = RoundedRectangle(
                pos=self.summary_card.pos, size=self.summary_card.size, radius=[dp(8)]
            )
        self.summary_card.bind(
            pos=lambda i, v: setattr(self.summary_bg, 'pos', v),
            size=lambda i, v: setattr(self.summary_bg, 'size', v)
        )

        lbl_sum_title = Label(
            text="[b]订单汇总[/b]", markup=True, font_size=dp(12), color=ACCENT,
            size_hint_y=None, height=dp(16), halign='left'
        )
        lbl_sum_title.bind(size=lbl_sum_title.setter('text_size'))
        self.summary_card.add_widget(lbl_sum_title)

        row_subtotal = BoxLayout(size_hint_y=None, height=dp(16))
        lbl_sub = Label(text="小计", color=SUBTEXT, font_size=dp(11), halign='left')
        lbl_sub.bind(size=lbl_sub.setter('text_size'))
        row_subtotal.add_widget(lbl_sub)
        self.lbl_subtotal = Label(text="¥0.00", color=TEXT, font_size=dp(11), halign='right')
        self.lbl_subtotal.bind(size=self.lbl_subtotal.setter('text_size'))
        row_subtotal.add_widget(self.lbl_subtotal)
        self.summary_card.add_widget(row_subtotal)

        row_delivery = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(6))
        lbl_del = Label(text="配送费", color=SUBTEXT, font_size=dp(11),
                        halign='left', size_hint_x=0.5)
        lbl_del.bind(size=lbl_del.setter('text_size'))
        row_delivery.add_widget(lbl_del)
        self.inp_delivery = styled_small_input('0')
        self.inp_delivery.bind(text=self._on_charge_change)
        row_delivery.add_widget(self.inp_delivery)
        self.summary_card.add_widget(row_delivery)

        row_service = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(6))
        lbl_srv = Label(text="服务费", color=SUBTEXT, font_size=dp(11),
                        halign='left', size_hint_x=0.5)
        lbl_srv.bind(size=lbl_srv.setter('text_size'))
        row_service.add_widget(lbl_srv)
        self.inp_service = styled_small_input('0')
        self.inp_service.bind(text=self._on_charge_change)
        row_service.add_widget(self.inp_service)
        self.summary_card.add_widget(row_service)

        row_total = BoxLayout(size_hint_y=None, height=dp(22))
        lbl_gt = Label(text="总计", color=TEXT, font_size=dp(13), bold=True, halign='left')
        lbl_gt.bind(size=lbl_gt.setter('text_size'))
        row_total.add_widget(lbl_gt)
        self.lbl_grand_total = Label(text="¥0.00", color=ACCENT, font_size=dp(14), bold=True, halign='right')
        self.lbl_grand_total.bind(size=self.lbl_grand_total.setter('text_size'))
        row_total.add_widget(self.lbl_grand_total)
        self.summary_card.add_widget(row_total)

        order_panel.add_widget(self.summary_card)

        # ── 3. 操作按钮（清空与保存打印）────────────────────────────────────
        button_row = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(40), spacing=dp(6))
        
        btn_clear = RoundedButton(
            text='清空', bg_color=DANGER,
            size_hint_x=0.35, size_hint_y=None, height=dp(40),
            font_size=dp(13), bold=True
        )
        btn_clear.bind(on_press=lambda *_: self.clear_form())
        button_row.add_widget(btn_clear)

        self.btn_save_bill = RoundedButton(
            text='保存', bg_color=ACCENT2,
            size_hint_x=0.65, size_hint_y=None, height=dp(40),
            font_size=dp(13), bold=True
        )
        self.btn_save_bill.bind(on_press=lambda *_: self.process_save_bill())
        button_row.add_widget(self.btn_save_bill)

        order_panel.add_widget(button_row)

        # ── 编辑历史账单时的提示条（平时隐藏）──────────────────────────────
        self.edit_bar = BoxLayout(orientation='horizontal', size_hint_y=None,
                                  height=0, opacity=0, disabled=True, spacing=dp(6))
        self.lbl_edit_bar = Label(
            text='', font_size=dp(11), color=(1.0, 0.75, 0.30, 1),
            halign='left', valign='middle', shorten=True, shorten_from='right'
        )
        self.lbl_edit_bar.bind(size=self.lbl_edit_bar.setter('text_size'))
        btn_cancel_edit = Button(
            text='取消修改', size_hint_x=None, width=dp(70),
            background_normal='', background_color=(0, 0, 0, 0), color=DANGER,
            font_size=dp(11), bold=True
        )
        btn_cancel_edit.bind(on_press=lambda *_: self.cancel_edit_bill())
        self.edit_bar.add_widget(self.lbl_edit_bar)
        self.edit_bar.add_widget(btn_cancel_edit)
        order_panel.add_widget(self.edit_bar)

        # ── 5. 底部留白（确保按钮不贴住底部导航栏）─────────────────────────
        order_panel.add_widget(Label(size_hint_y=None, height=dp(80)))

        body.add_widget(order_panel)
        root.add_widget(body)

        self.add_widget(root)

    def _update_bg(self, instance, value):
        self._bg_rect.pos = instance.pos
        self._bg_rect.size = instance.size

    def on_enter(self):
        self.refresh_data()
        self._refresh_order_list()

    def _on_grid_width(self, instance, width):
        if width > dp(240):
            instance.cols = 2
        else:
            instance.cols = 1

    def toggle_customer_info(self, *args):
        if self.cust_inputs.height == 0:
            self.cust_inputs.height = dp(48)
            self.cust_inputs.opacity = 1
            self.cust_inputs.disabled = False
            self.btn_toggle_cust.text = '收起'
            self.title_cust.text = '[b]顾客信息[/b]'
        else:
            self.cust_inputs.height = 0
            self.cust_inputs.opacity = 0
            self.cust_inputs.disabled = True
            self.btn_toggle_cust.text = '展开'
            self.title_cust.text = '[b]顾客信息[/b]（散客）'

    def _expand_customer_info(self):
        self.cust_inputs.height = dp(48)
        self.cust_inputs.opacity = 1
        self.cust_inputs.disabled = False
        self.btn_toggle_cust.text = '收起'
        self.title_cust.text = '[b]顾客信息[/b]'

    # ── 菜品备注 ──────────────────────────────────────────────────────────────
    def _edit_item_note(self, item_data):
        content = BoxLayout(orientation='vertical', padding=dp(12), spacing=dp(8))
        content.add_widget(Label(
            text=f"为「{item_data['item_name']}」填写备注（如：不要辣、少冰）",
            color=TEXT, font_size=dp(12), halign='left', valign='middle',
            size_hint_y=None, height=dp(30)
        ))
        inp = styled_input('留空表示清除备注')
        inp.text = item_data.get('note', '') or ''
        content.add_widget(inp)
        btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        btn_ok = styled_btn('确定', bg=ACCENT)
        btn_cancel = styled_btn('取消', bg=(0.35, 0.35, 0.40, 1))
        btn_row.add_widget(btn_ok)
        btn_row.add_widget(btn_cancel)
        content.add_widget(btn_row)
        p = Popup(title='菜品备注', content=content, size_hint=(0.85, None), height=dp(220),
                  background_color=CARD, title_color=TEXT, separator_color=ACCENT)

        def confirm(*_):
            item_data['note'] = inp.text.strip()
            p.dismiss()
            self._refresh_order_list()

        btn_ok.bind(on_press=confirm)
        btn_cancel.bind(on_press=p.dismiss)
        p.open()

    def _on_menu_search_change(self, instance, text):
        Clock.unschedule(self._do_menu_search)
        Clock.schedule_once(lambda dt: self._do_menu_search(text), 0.3)

    def _do_menu_search(self, text):
        if text.strip():
            filtered = [i for i in self.menu_data
                        if text.lower() in i['item_name'].lower()]
        else:
            filtered = self.menu_data
        self._build_menu_grid(filtered)

    def _build_menu_grid(self, items):
        self.menu_grid.clear_widgets()
        if not items:
            self.menu_grid.add_widget(Label(
                text='未找到菜品', color=SUBTEXT,
                font_size=dp(13), size_hint_y=None, height=dp(40)
            ))
            return
        for item in items:
            tile = MenuTile(item, on_tap=self._on_menu_tap)
            self.menu_grid.add_widget(tile)

    def _on_menu_tap(self, item):
        self._add_to_order(item, 1)

    def _add_to_order(self, item, qty):
        subtotal = item['price'] * qty
        for existing in self.current_items:
            # 只有同名且都没有备注时才合并；带备注的菜品单独成行
            if existing['item_name'] == item['item_name'] and not (existing.get('note') or '').strip():
                existing['quantity'] += qty
                existing['subtotal'] += subtotal
                self._refresh_order_list()
                return
        self.current_items.append({
            'item_name': item['item_name'],
            'price': item['price'],
            'quantity': qty,
            'subtotal': subtotal,
            'note': ''
        })
        self._refresh_order_list()

    def _change_item_qty(self, item_data, delta):
        new_qty = item_data['quantity'] + delta
        if new_qty <= 0:
            self._remove_from_order(item_data)
        else:
            item_data['quantity'] = new_qty
            item_data['subtotal'] = item_data['price'] * new_qty
            self._refresh_order_list()

    def _remove_from_order(self, item_data):
        self.current_items = [i for i in self.current_items
                              if i is not item_data]
        self._refresh_order_list()

    def _on_charge_change(self, instance, text):
        self._refresh_order_list()

    def _refresh_order_list(self):
        self.order_list.clear_widgets()
        self.subtotal_amount = sum(i['subtotal'] for i in self.current_items)

        if not self.current_items:
            lbl_empty = Label(
                text='尚未添加菜品\n点击菜单菜品开始点单',
                color=SUBTEXT, font_size=dp(13), halign='center', valign='middle',
                size_hint_y=None, height=dp(100)
            )
            lbl_empty.bind(size=lbl_empty.setter('text_size'))
            self.order_list.add_widget(lbl_empty)
        else:
            for item in self.current_items:
                row = OrderItemRow(item, on_qty_change=self._change_item_qty,
                                   on_remove=self._remove_from_order,
                                   on_note_edit=self._edit_item_note)
                self.order_list.add_widget(row)

        try:
            del_charge = float(self.inp_delivery.text.strip() or '0')
            srv_charge = float(self.inp_service.text.strip() or '0')
        except ValueError:
            del_charge = 0.0
            srv_charge = 0.0

        self.grand_total = self.subtotal_amount + del_charge + srv_charge

        self.lbl_subtotal.text = f"¥{self.subtotal_amount:.2f}"
        self.lbl_grand_total.text = f"¥{self.grand_total:.2f}"

    def clear_form(self):
        """清空当前订单。仅在用户明确点击清空时调用。"""
        self.inp_name.text = ''
        self.current_items = []
        # 清空后仍保持输入框展开的默认形态
        self.cust_inputs.height = dp(48)
        self.cust_inputs.opacity = 1
        self.cust_inputs.disabled = False
        self.btn_toggle_cust.text = '收起'
        self.title_cust.text = '[b]顾客信息[/b]'
        self._exit_edit_mode()
        self._refresh_order_list()

    # ── 历史账单编辑模式 ──────────────────────────────────────────────────────
    def load_bill_for_edit(self, bill_id):
        """从数据库载入一张历史账单进入“修改模式”。返回是否成功。"""
        details = get_bill_details(bill_id)
        if not details:
            show_popup('错误', '未找到该账单。')
            return False
        info = details['info']
        self.editing_bill_id = bill_id
        self.editing_bill_date = info.get('bill_date', '')
        self.editing_bill_time = info.get('bill_time', '')

        # 还原顾客姓名（桌号）并展开顾客信息输入框
        name = (info.get('customer_name') or '').strip()
        self.inp_name.text = '' if name == '散客' else name
        self._expand_customer_info()

        # 还原菜品明细（含备注）
        self.current_items = []
        for it in details['items']:
            self.current_items.append({
                'item_name': it['item_name'],
                'price': float(it['price']),
                'quantity': int(it['quantity']),
                'subtotal': float(it['subtotal']),
                'note': it.get('note', '') or ''
            })

        # 还原费用（设置输入框时先解除联动，最后统一刷新）
        self.inp_delivery.unbind(text=self._on_charge_change)
        self.inp_service.unbind(text=self._on_charge_change)
        self.inp_delivery.text = str(info.get('delivery_charge', 0.0))
        self.inp_service.text = str(info.get('service_charge', 0.0))
        self.inp_delivery.bind(text=self._on_charge_change)
        self.inp_service.bind(text=self._on_charge_change)

        # 界面进入修改模式
        self.btn_save_bill.text = '保存修改'
        self.edit_bar.height = dp(30)
        self.edit_bar.opacity = 1
        self.edit_bar.disabled = False
        self.lbl_edit_bar.text = f'正在修改账单 #{bill_id}（{self.editing_bill_date} {self.editing_bill_time}）'

        self._refresh_order_list()
        return True

    def _exit_edit_mode(self):
        self.editing_bill_id = None
        self.editing_bill_date = None
        self.editing_bill_time = None
        if hasattr(self, 'btn_save_bill'):
            self.btn_save_bill.text = '保存'
        if hasattr(self, 'edit_bar'):
            self.edit_bar.height = 0
            self.edit_bar.opacity = 0
            self.edit_bar.disabled = True
            self.lbl_edit_bar.text = ''

    def cancel_edit_bill(self):
        """退出修改模式并恢复到新建账单的默认费用。"""
        self._exit_edit_mode()
        self.clear_form()
        self.refresh_data()
        self.inp_delivery.text = str(self.settings.get('default_delivery_charge', 0.0))
        self.inp_service.text = str(self.settings.get('default_service_charge', 0.0))
        show_popup('已取消', '已退出修改模式，未保存任何更改。')

    def refresh_data(self):
        self.settings = get_settings()
        rest_name = self.settings.get('restaurant_name', '点餐收银')
        self.title_label.text = f'[b]{rest_name}[/b]'
        self.menu_data = get_menu_items()

        # 修改历史账单时，不要用默认费用覆盖账单里的费用
        if self.editing_bill_id is None:
            self.inp_delivery.text = str(self.settings.get('default_delivery_charge', 0.0))
            self.inp_service.text = str(self.settings.get('default_service_charge', 0.0))

        self.lbl_total_items.text = f"菜品总数：{len(self.menu_data)}"

        self._build_menu_grid(self.menu_data)

    def _validate_and_collect(self):
        if not self.current_items:
            show_popup('空账单', '请至少添加一道菜品。')
            return None
        cust_name = self.inp_name.text.strip() or '散客'
        # 手机号、地址输入框已移除；保留旧字段为空串以兼容数据库结构
        return cust_name, '', ''

    def process_save_bill(self, silent=False):
        """
        保存账单流程（小票生成/打印功能暂时停用，相关代码保留供后续恢复）：
          1. 校验输入
          2. 保存到 SQLite 数据库（新建或更新已有账单）
          3. 显示成功/错误弹窗
        不会清空订单 —— 只有 clear_form() 才清空。
        若处于“修改模式”（editing_bill_id 非空），则更新原账单。
        """
        data = self._validate_and_collect()
        if not data:
            return None
        cust_name, cust_phone, cust_addr = data

        try:
            del_charge = float(self.inp_delivery.text.strip() or '0')
            srv_charge = float(self.inp_service.text.strip() or '0')
        except ValueError:
            show_popup('校验错误', '费用必须是有效的数字。')
            return None

        try:
            is_edit = self.editing_bill_id is not None
            if is_edit:
                ok, msg = update_bill(
                    self.editing_bill_id, cust_name, self.current_items,
                    self.subtotal_amount,
                    delivery_charge=del_charge, service_charge=srv_charge
                )
                if not ok:
                    show_popup('错误', msg)
                    return None
                bill_id = self.editing_bill_id
                bill_date = self.editing_bill_date
                bill_time = self.editing_bill_time
            else:
                bill_id, bill_date, bill_time = save_bill(
                    cust_name, cust_phone, cust_addr,
                    self.current_items, self.subtotal_amount,
                    delivery_charge=del_charge, service_charge=srv_charge
                )

            # ── 小票生成 / 蓝牙打印：暂时停用（需要时取消注释即可恢复）────────
            # 注意：恢复时取消下面对应的外层注释，内层逻辑保持原样即可；
            # 小票打印功能当前用不到，先只保存账单到数据库。
            if not silent:
                verb = '已更新' if is_edit else '已保存'
                show_popup(f'账单{verb}', f"账单 #{bill_id} {verb}。")

            # cust_info = {'customer_name': cust_name, 'phone': cust_phone, 'address': cust_addr}
            # filepath = generate_receipt(
            #     bill_id, bill_date, bill_time,
            #     cust_info, self.current_items,
            #     self.subtotal_amount, self.grand_total, self.settings,
            #     delivery_charge=del_charge, service_charge=srv_charge
            # )
            #
            # pdf_saved = os.path.exists(filepath)
            #
            # if not silent:
            #     printer_mac = self.settings.get('printer_mac', '')
            #     done_word = '已更新并打印' if is_edit else '已保存并打印'
            #     if not printer_mac:
            #         verb = '已更新' if is_edit else '已保存'
            #         msg = f"账单 #{bill_id} {verb}。\nPDF 已生成至：\n{filepath}\n\n设置中尚未选择打印机。"
            #         if not pdf_saved:
            #             msg += "\n警告：PDF 文件可能未正确保存。"
            #         show_popup(f'账单{verb}（未配置打印机）', msg)
            #     else:
            #         success, error_msg = printer.print_bill(
            #             printer_mac, bill_id, bill_date, bill_time,
            #             cust_info, self.current_items,
            #             self.subtotal_amount, self.grand_total, self.settings,
            #             delivery_charge=del_charge, service_charge=srv_charge
            #         )
            #
            #         if success:
            #             msg = f"账单 #{bill_id} {done_word}。\nPDF 位置：\n{filepath}"
            #             if not pdf_saved:
            #                 msg += "\n警告：PDF 文件可能未正确保存。"
            #             show_popup('成功', msg)
            #         else:
            #             verb = '已更新' if is_edit else '已保存'
            #             msg = f"账单 #{bill_id} {verb}。\nPDF 位置：\n{filepath}\n\n打印机错误：\n{error_msg}"
            #             show_popup('打印机错误', msg)

            return bill_id, bill_date, bill_time, cust_name, cust_phone, cust_addr, del_charge, srv_charge

        except Exception as e:
            import traceback
            traceback.print_exc()
            show_popup('错误', f'保存账单失败：\n{e}')
            return None
