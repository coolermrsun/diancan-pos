import os
import sys
from datetime import datetime
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont


# 注册内置中文 CID 字体（无需外部字体文件，可直接输出中文）
_CJK_FONT = "STSong-Light"
_cjk_registered = False


def _get_cjk_font():
    """获取可用的中文字体名称；首次调用时注册 ReportLab 内置中文字体。"""
    global _cjk_registered
    if not _cjk_registered:
        try:
            pdfmetrics.registerFont(UnicodeCIDFont(_CJK_FONT))
            _cjk_registered = True
        except Exception:
            _cjk_registered = True
    return _CJK_FONT


def _truncate(text, max_width, font_name, font_size):
    """按实际字宽截断文本，避免超出小票宽度。"""
    text = str(text)
    result = ""
    for ch in text:
        candidate = result + ch
        if pdfmetrics.stringWidth(candidate, font_name, font_size) > max_width:
            break
        result = candidate
    return result


def get_receipts_dir():
    """
    返回小票保存目录。
    安卓端：/storage/emulated/0/Documents/RestaurantPOS/Receipts/
    桌面端：./receipts/（脚本所在目录）
    """
    from kivy.utils import platform

    if platform == 'android':
        try:
            from jnius import autoclass
            Environment = autoclass('android.os.Environment')
            docs_path = Environment.getExternalStoragePublicDirectory(
                Environment.DIRECTORY_DOCUMENTS
            ).getAbsolutePath()
            d = os.path.join(docs_path, 'RestaurantPOS', 'Receipts')
            os.makedirs(d, exist_ok=True)
            return d
        except Exception as e:
            # 安卓端不允许静默回退！
            import traceback
            tb = traceback.format_exc()
            raise RuntimeError(f"无法创建或访问公共 Documents 目录。\n请确保已授予存储权限。\n错误：{e}\n堆栈：{tb}")
    else:
        # 桌面端 / 回退路径：保存在源文件旁
        base = os.path.dirname(os.path.abspath(__file__))
        d = os.path.join(base, 'receipts')
        os.makedirs(d, exist_ok=True)
        return d


def generate_receipt(bill_id, bill_date, bill_time, customer_info, items, subtotal_amount, total_amount, settings, delivery_charge=0.0, service_charge=0.0):
    """
    生成适配 80mm 热敏打印机的 PDF 小票。
    返回已保存 PDF 的绝对路径。
    """
    receipts_dir = get_receipts_dir()
    # 文件名带时间戳，保证每张小票唯一且便于查找
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filepath = os.path.join(receipts_dir, f"小票_{ts}.pdf")

    # 80 mm 小票宽度（3.15 in × 72 pt/in ≈ 226.8 pt）
    width = 226.8
    margin = 10
    logo_path = settings.get('logo_path', '')
    logo_exists = logo_path and os.path.exists(logo_path)
    logo_h = 90 if logo_exists else 0
    base_h = 360
    items_h = sum(25 if (it.get('note') or '').strip() else 15 for it in items)
    charges_h = 0
    if float(delivery_charge) > 0: charges_h += 13
    if float(service_charge) > 0: charges_h += 13
    if charges_h > 0: charges_h += 13  # 小计行
    height = base_h + logo_h + items_h + charges_h

    font = _get_cjk_font()

    c = rl_canvas.Canvas(filepath, pagesize=(width, height))
    y = height - 15
    usable_w = width - margin * 2

    # 店铺标志
    if logo_exists:
        try:
            c.drawImage(logo_path, (width - 100) / 2, y - 80,
                        width=100, height=80, preserveAspectRatio=True, mask='auto')
            y -= 90
        except Exception:
            pass

    # 抬头
    c.setFont(font, 16)
    c.drawCentredString(width / 2, y, _truncate(settings.get('restaurant_name', '餐厅') or '餐厅', usable_w, font, 16))
    y -= 18
    c.setFont(font, 8)
    c.drawCentredString(width / 2, y, _truncate(settings.get('address', ''), usable_w, font, 8))
    y -= 11
    c.drawCentredString(width / 2, y, _truncate(f"电话：{settings.get('phone', '')}", usable_w, font, 8))
    y -= 14

    # 分隔线
    c.setDash(2, 2)
    c.line(margin, y, width - margin, y)
    c.setDash()
    y -= 13

    # 账单信息
    c.setFont(font, 8)
    c.drawString(margin, y, f"单号：{bill_id}")
    y -= 11
    c.setFont(font, 7)
    c.drawString(margin, y, f"日期：{bill_date}")
    c.drawRightString(width - margin, y, f"时间：{bill_time}")
    y -= 13

    # 顾客信息
    cust_name = customer_info.get('customer_name', '').strip()
    cust_phone = customer_info.get('phone', '').strip()
    cust_addr = customer_info.get('address', '').strip()

    has_cust = (cust_name and cust_name != '散客') or cust_phone or cust_addr
    if has_cust:
        c.setDash(2, 2)
        c.line(margin, y, width - margin, y)
        c.setDash()
        y -= 11
        c.setFont(font, 8)
        c.drawString(margin, y, "顾客信息：")
        y -= 11
        c.setFont(font, 7)
        if cust_name and cust_name != '散客':
            c.drawString(margin, y, _truncate(cust_name, usable_w, font, 7))
            y -= 10
        if cust_phone:
            c.drawString(margin, y, f"电话：{cust_phone}")
            y -= 10
        if cust_addr:
            c.drawString(margin, y, _truncate(cust_addr, usable_w, font, 7))
            y -= 10
        y -= 3

    c.setDash(2, 2)
    c.line(margin, y, width - margin, y)
    c.setDash()
    y -= 12

    # 明细表头
    c.setFont(font, 7)
    c.drawString(margin, y, "菜品")
    c.drawString(width - 92, y, "单价")
    c.drawString(width - 56, y, "数量")
    c.drawRightString(width - margin, y, "金额")
    y -= 9
    c.setDash(2, 2)
    c.line(margin, y, width - margin, y)
    c.setDash()
    y -= 13

    # 明细
    c.setFont(font, 7)
    for item in items:
        name = _truncate(item['item_name'], 70, font, 7)
        c.drawString(margin, y, name)
        c.drawString(width - 92, y, f"{item['price']:.0f}")
        c.drawString(width - 54, y, str(item['quantity']))
        c.drawRightString(width - margin, y, f"{item['subtotal']:.0f}")
        y -= 13
        # 菜品备注：另起一行缩进显示
        note = (item.get('note') or '').strip()
        if note:
            c.setFont(font, 6)
            c.drawString(margin + 8, y, _truncate(f"备注：{note}", usable_w - 8, font, 6))
            c.setFont(font, 7)
            y -= 10

    y -= 4
    c.setDash(2, 2)
    c.line(margin, y, width - margin, y)
    c.setDash()
    y -= 13

    # 小计与附加费
    if float(delivery_charge) > 0 or float(service_charge) > 0:
        c.setFont(font, 7)
        c.drawString(margin, y, "小计：")
        c.drawRightString(width - margin, y, f"¥{subtotal_amount:.2f}")
        y -= 13

        c.setFont(font, 7)
        if float(delivery_charge) > 0:
            c.drawString(margin, y, "配送费：")
            c.drawRightString(width - margin, y, f"¥{delivery_charge:.2f}")
            y -= 13
        if float(service_charge) > 0:
            c.drawString(margin, y, "服务费：")
            c.drawRightString(width - margin, y, f"¥{service_charge:.2f}")
            y -= 13

        y -= 4
        c.setDash(2, 2)
        c.line(margin, y, width - margin, y)
        c.setDash()
        y -= 18
    else:
        y -= 5

    # 总计
    c.setFont(font, 11)
    c.drawString(margin, y, "合计：")
    c.drawRightString(width - margin, y, f"¥{total_amount:.2f}")
    y -= 28

    # 底部留言 —— 支持多行（按换行符拆分）
    c.setFont(font, 8)
    footer_msg = (settings.get('custom_receipt_message', '') or '').strip() if settings else ''
    if not footer_msg:
        footer_msg = "感谢光临！"
    for line in footer_msg.split('\n'):
        line = line.strip()
        if line:
            c.drawCentredString(width / 2, y, _truncate(line, usable_w, font, 8))
            y -= 11

    c.save()

    # 确认文件确实已写入磁盘
    if not os.path.exists(filepath):
        raise IOError(f"文件保存失败。可能权限不足或路径不可访问：{filepath}")

    return filepath
