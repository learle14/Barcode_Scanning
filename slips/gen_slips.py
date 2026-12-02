import os 
import barcode 
from barcode.writer import ImageWriter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors

def create_barcode_image(data_string, filename):
    code128 = barcode.get_barcode_class('code128')
    my_barcode = code128(data_string, writer=ImageWriter())
    options = {"module_height": 10.0, "font_size": 8, "text_distance": 3.0, "quiet_zone": 2.0}
    saved_path = my_barcode.save(filename, options=options)
    return saved_path

def generate_packing_slip(order_data, output_pdf):
    c = canvas.Canvas(output_pdf, pagesize=letter)
    width, height = letter

    # Header & Order Barcode
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, height - 60, "PACKING SLIP")

    temp_prefix = f"temp_{order_data['order_id']}"
    barcode_path = create_barcode_image(order_data["order_id"], temp_prefix)
    c.drawImage(barcode_path, width - 230, height - 85, width=180, height=50, mask='auto')

    # Order & Shipping Details
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 90, f"Order ID: {order_data['order_id']}")
    c.drawString(50, height - 105, f"Order Date: {order_data['date']}")

    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, height - 140, "Ship To:")
    c.setFont("Helvetica", 10)
    y_pos = height - 155
    for line in order_data["shipping_address"]:
        c.drawString(50, y_pos, line)
        y_pos -= 15

    # Line Items Table
    table_data = [["SKU", "Item Description", "Qty"]]
    for item in order_data["items"]:
        table_data.append([item["sku"], item["name"], str(item["qty"])])

    table = Table(table_data, colWidths=[120, 320, 70])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (2, 0), (2, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
    ]))

    table.wrapOn(c, width, height)
    table_height = table._height
    table.drawOn(c, 50, y_pos - 30 - table_height)

    c.save()
    if os.path.exists(barcode_path):
        os.remove(barcode_path)

# List of 6 sample orders
orders = [
    {
        "order_id": "ORD-2026-8841",
        "date": "2026-11-30",
        "shipping_address": [
            "Alex Rivera",
            "742 Evergreen Terrace",
            "Amherst, MA 01002"
        ],
        "items": [
            {"sku": "SNS-BME690", "name": "Environmental Sensor Module", "qty": 4},
            {"sku": "MCU-ESP32D", "name": "ESP32 Development Board", "qty": 1},
            {"sku": "CBL-JST-04", "name": "4-Pin Jumper Wire Harness", "qty": 2},
        ]
    },
    {
        "order_id": "ORD-2026-8842",
        "date": "2026-11-30",
        "shipping_address": [
            "Jordan Taylor",
            "118 Maple Street, Apt 4B",
            "Northampton, MA 01060"
        ],
        "items": [
            {"sku": "PWR-LIPO-2A", "name": "3.7V 2000mAh LiPo Battery Pack", "qty": 2},
            {"sku": "CHG-TP4056", "name": "USB-C LiPo Charger Module", "qty": 2},
        ]
    },
    {
        "order_id": "ORD-2026-8843",
        "date": "2026-11-30",
        "shipping_address": [
            "Morgan Chen",
            "890 Commonwealth Ave",
            "Boston, MA 02215"
        ],
        "items": [
            {"sku": "DSP-OLED-096", "name": "0.96-inch I2C OLED Display", "qty": 3},
            {"sku": "BRD-PROTO-830", "name": "830-Point Solderless Breadboard", "qty": 1},
            {"sku": "RES-KIT-600", "name": "1/4W Metal Film Resistor Assortment", "qty": 1},
            {"sku": "LED-RGB-5MM", "name": "5mm Common Cathode RGB LED (10-Pack)", "qty": 2},
        ]
    },
    {
        "order_id": "ORD-2026-8844",
        "date": "2026-11-30",
        "shipping_address": [
            "Samira Patel",
            "45 Pleasant Street",
            "Worcester, MA 01609"
        ],
        "items": [
            {"sku": "MTR-STEP-17", "name": "NEMA 17 Bipolar Stepper Motor", "qty": 4},
            {"sku": "DRV-TMC2209", "name": "Silent Stepper Motor Driver", "qty": 4},
        ]
    },
    {
        "order_id": "ORD-2026-8845",
        "date": "2026-11-30",
        "shipping_address": [
            "Casey Brooks",
            "210 Elmwood Drive",
            "Springfield, MA 01103"
        ],
        "items": [
            {"sku": "SNS-TOF-53L", "name": "Time-of-Flight Laser Distance Sensor", "qty": 2},
            {"sku": "ENC-ABS-100", "name": "Waterproof ABS Project Enclosure", "qty": 1},
            {"sku": "GLD-PG7-10", "name": "Nylon Cable Gland PG7 (10-Pack)", "qty": 1},
        ]
    },
    {
        "order_id": "ORD-2026-8846",
        "date": "2026-11-30",
        "shipping_address": [
            "Casey Brooks",
            "240 Easy Drive",
            "Springfield, MA 01103"
        ],
        "items": [
            {"sku": "APY-NSU-13", "name": "Air Quality Detector", "qty": 1},
            {"sku": "ALT-ABY-10", "name": "Power Supply", "qty": 1},
            {"sku": "SLV-PSG-110", "name": "Silver Cable", "qty": 1},
        ]
    }
]

# Loop through all orders and generate a separate PDF for each
for order in orders:
    filename = f"packing_slip_{order['order_id']}.pdf"
    generate_packing_slip(order, filename)
    print(f"Generated: {filename}")
