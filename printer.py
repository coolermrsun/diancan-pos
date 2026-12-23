import os
import time


def is_android():
    try:
        from kivy.utils import platform
        return platform == 'android'
    except Exception:
        return 'ANDROID_ARGUMENT' in os.environ or 'ANDROID_BOOTLOGO' in os.environ

ESC = b'\x1b'
GS = b'\x1d'


def _enc(text):
    """将中文文本编码为 GBK（兼容中文热敏打印机），无法编码的字符用问号代替。"""
    return str(text).encode('gbk', errors='replace')


def _display_width(text):
    """计算文本在 58mm 热敏打印机上的显示宽度（中文等全角字符占 2 列）。"""
    width = 0
    for ch in str(text):
        width += 2 if ord(ch) > 0x7F else 1
    return width


def _left_right(left_str, right_str, width=32):
    """左右对齐：左侧文本左对齐、右侧文本右对齐，中间用空格补齐。"""
    left_str = str(left_str)
    right_str = str(right_str)
    space_len = width - _display_width(left_str) - _display_width(right_str)
    if space_len < 1:
        space_len = 1
    return left_str + " " * space_len + right_str


def _fit(text, width):
    """按显示宽度截断文本，超长时截断。"""
    text = str(text)
    out = ""
    used = 0
    for ch in text:
        w = 2 if ord(ch) > 0x7F else 1
        if used + w > width:
            break
        out += ch
        used += w
    return out


def get_paired_printers():
    """
    返回已配对的蓝牙设备字典：{ "设备名称": "MAC_地址" }。
    """
    if not is_android():
        print("[桌面端回退] 调用了 get_paired_printers()")
        return {"桌面打印机 1": "00:11:22:33:44:55", "桌面打印机 2": "AA:BB:CC:DD:EE:FF"}

    try:
        from jnius import autoclass
        BluetoothAdapter = autoclass('android.bluetooth.BluetoothAdapter')
        adapter = BluetoothAdapter.getDefaultAdapter()
        if not adapter:
            return {}

        if not adapter.isEnabled():
            return {}

        paired_devices = adapter.getBondedDevices().toArray()
        printers = {}
        for device in paired_devices:
            name = device.getName()
            mac = device.getAddress()
            if name and mac:
                print(f"[蓝牙调试] 发现已配对设备：{name} - MAC：{mac}")
                printers[name] = mac

        print(f"[蓝牙调试] 共发现设备数：{len(printers)}")
        return printers
    except Exception as e:
        print(f"获取已配对打印机出错：{e}")
        return {}


def print_raw_data(mac_address, data_bytes):
    """
    通过 SPP 连接蓝牙设备并发送 data_bytes 数据。
    """
    if not mac_address:
        return False, "未提供打印机 MAC 地址。"

    if not is_android():
        print(f"[桌面端回退] 模拟向 {mac_address} 打印 {len(data_bytes)} 字节")
        return True, "已在桌面端模拟打印"

    try:
        from jnius import autoclass
        BluetoothAdapter = autoclass('android.bluetooth.BluetoothAdapter')
        UUID = autoclass('java.util.UUID')

        adapter = BluetoothAdapter.getDefaultAdapter()
        if not adapter:
            return False, "此设备上没有找到蓝牙适配器。"

        device = adapter.getRemoteDevice(mac_address)

        # 标准 SPP（串口协议）UUID
        uuid = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")

        # 创建不安全的 RFCOMM 套接字，已配对时跳过配对提示
        socket = device.createInsecureRfcommSocketToServiceRecord(uuid)

        # 取消搜索，因为搜索会明显拖慢连接速度
        adapter.cancelDiscovery()

        socket.connect()
        output_stream = socket.getOutputStream()

        # 按 1024 字节分块写入
        chunk_size = 1024
        for i in range(0, len(data_bytes), chunk_size):
            chunk = data_bytes[i:i + chunk_size]
            output_stream.write(chunk)
            output_stream.flush()
            time.sleep(0.05)  # 短暂延迟，避免廉价打印机缓冲区溢出

        time.sleep(0.2)  # 等待最后一块数据完全发送
        socket.close()

        return True, "打印成功"
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"蓝牙打印出错：{e}\n{tb}")
        return False, str(e)


def print_test(mac_address):
    """
    打印一张简单的测试小票，用于验证连接与排版。
    """
    init_printer = ESC + b'@'
    bold_on = ESC + b'E' + b'\x01'
    bold_off = ESC + b'E' + b'\x00'
    align_center = ESC + b'a' + b'\x01'
    align_left = ESC + b'a' + b'\x00'
    cut_paper = GS + b'V' + b'\x42' + b'\x00'

    import datetime
    dt_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    data = init_printer
    data += align_center + bold_on + _enc("点餐收银 测试打印\n") + bold_off
    data += _enc("打印机连接成功\n")
    data += _enc(dt_str + "\n\n\n\n")
    data += cut_paper

    return print_raw_data(mac_address, data)


def print_bill(mac_address, bill_id, bill_date, bill_time, customer_info, items, subtotal_amount, total_amount, settings, delivery_charge=0.0, service_charge=0.0):
    """
    将账单数据格式化为 ESC/POS 指令并发送给打印机。
    按标准 58mm 打印机（每行 32 字符）设计，以获得最大兼容性。
    """
    init_printer = ESC + b'@'
    bold_on = ESC + b'E' + b'\x01'
    bold_off = ESC + b'E' + b'\x00'
    align_center = ESC + b'a' + b'\x01'
    align_left = ESC + b'a' + b'\x00'
    align_right = ESC + b'a' + b'\x02'
    cut_paper = GS + b'V' + b'\x42' + b'\x00'
    double_size = GS + b'!' + b'\x11'
    normal_size = GS + b'!' + b'\x00'

    data = init_printer

    # 抬头
    data += align_center + bold_on + double_size
    rest_name = _fit(settings.get('restaurant_name', '餐厅') or '餐厅', 16)
    data += _enc(rest_name + "\n")
    data += normal_size + bold_off

    address = settings.get('address', '')
    if address:
        data += _enc(_fit(address, 32) + "\n")

    phone = settings.get('phone', '')
    if phone:
        data += _enc("电话：" + phone + "\n")

    data += b"-" * 32 + b"\n"

    # 账单信息
    data += align_left + bold_on + _enc(f"单号：{bill_id}\n") + bold_off
    data += _enc(_left_right(f"日期：{bill_date}", f"时间：{bill_time}") + "\n")

    # 顾客信息
    cust_name = customer_info.get('customer_name', '').strip()
    cust_phone = customer_info.get('phone', '').strip()
    cust_addr = customer_info.get('address', '').strip()
    has_cust = (cust_name and cust_name != '散客') or cust_phone or cust_addr

    if has_cust:
        data += b"-" * 32 + b"\n"
        data += bold_on + _enc("顾客信息：\n") + bold_off
        if cust_name and cust_name != '散客':
            data += _enc(_fit(cust_name, 32) + "\n")
        if cust_phone:
            data += _enc(f"电话：{cust_phone}\n")
        if cust_addr:
            data += _enc(_fit(cust_addr, 32) + "\n")

    data += b"-" * 32 + b"\n"

    # 菜品表头
    data += bold_on
    data += _enc(_left_right("菜品", "金额") + "\n")
    data += bold_off
    data += b"-" * 32 + b"\n"

    # 菜品
    for item in items:
        name = str(item['item_name'])
        qty_price = f"{item['quantity']}×{item['price']:.0f}"
        subt = f"{item['subtotal']:.0f}"

        # 菜名过长时先单独一行，数量/价格另起一行
        if _display_width(name) > 20:
            data += _enc(_fit(name, 32) + "\n")
            data += _enc(_left_right(f"  {qty_price}", subt) + "\n")
        else:
            line1 = _left_right(name, subt, 32)
            data += _enc(line1 + "\n")
            data += _enc(f"  {qty_price}\n")

        # 菜品备注：缩进另起一行
        note = (item.get('note') or '').strip()
        if note:
            data += _enc("  备注：" + _fit(note, 26) + "\n")

    data += b"-" * 32 + b"\n"

    # 小计与附加费
    if float(delivery_charge) > 0 or float(service_charge) > 0:
        data += _enc(_left_right("小计：", f"¥{subtotal_amount:.2f}") + "\n")
        if float(delivery_charge) > 0:
            data += _enc(_left_right("配送费：", f"¥{delivery_charge:.2f}") + "\n")
        if float(service_charge) > 0:
            data += _enc(_left_right("服务费：", f"¥{service_charge:.2f}") + "\n")
        data += b"-" * 32 + b"\n"

    # 总计
    data += bold_on + double_size
    data += _enc(_left_right("合计：", f"¥{total_amount:.0f}") + "\n")
    data += normal_size + bold_off

    data += b"\n"

    # 底部留言
    data += align_center
    footer_msg = (settings.get('custom_receipt_message', '') or '').strip()
    if not footer_msg:
        footer_msg = "感谢光临！"
    for line in footer_msg.split('\n'):
        line = line.strip()
        if line:
            data += _enc(_fit(line, 32) + "\n")

    data += b"\n\n\n\n"
    data += cut_paper

    return print_raw_data(mac_address, data)
