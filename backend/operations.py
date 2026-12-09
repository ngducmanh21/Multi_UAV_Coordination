"""Order validation and Excel intake for a Campus dispatch shift."""

from io import BytesIO
import math
from typing import Literal
from zipfile import BadZipFile, ZipFile

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from core.online.dispatch import route_cost
from core.online.workflow import MAX_DIM_CM, WorkflowEnv

MAX_ORDERS = 50
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
REQUIRED_COLUMNS = ("order_id", "pad_code", "mass_kg", "due_in_min")
COLUMNS = REQUIRED_COLUMNS + ("pickup_code", "sku", "quantity", "length_cm", "width_cm", "height_cm", "priority")


class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    order_id: str = Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    pad_code: str = Field(min_length=1, max_length=32)
    mass_kg: float = Field(gt=0, le=3)
    due_in_min: int = Field(ge=1, le=60)
    pickup_code: str | None = Field(default=None, max_length=32)
    sku: str = Field(default="HANG-LE", min_length=1, max_length=32, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    quantity: int = Field(default=1, ge=1, le=50)
    length_cm: float = Field(default=20, gt=0, le=40)
    width_cm: float = Field(default=15, gt=0, le=40)
    height_cm: float = Field(default=10, gt=0, le=40)
    priority: Literal["normal", "important", "urgent"] = "normal"

    @field_validator("pickup_code", mode="before")
    @classmethod
    def optional_pickup(cls, value):
        return None if value == "" else value

    @field_validator("mass_kg", "due_in_min", "quantity", "length_cm", "width_cm", "height_cm", mode="before")
    @classmethod
    def reject_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError("Nhập số, không dùng TRUE hoặc FALSE")
        return value


def delivery_pads(env):
    homes = {v["home"] for v in env.vehicles}
    return [p for p in env.config["campus"]["pads"] if p["node"] not in homes]


def pickup_pads(env):
    homes = {v["home"] for v in env.vehicles}
    return [p for p in env.config["campus"]["pads"] if p["node"] in homes]


def order_details(entry, pickup_node):
    return dict(sku=entry.sku.upper(), quantity=entry.quantity, pickup_node=pickup_node,
                dimensions_cm=[entry.length_cm, entry.width_cm, entry.height_cm],
                priority=entry.priority)


def check_orders(env, items):
    """Validate all rows before committing any. Retries with the same inputs are safe."""
    pads = {p["code"].upper(): p["node"] for p in delivery_pads(env)}
    pickups = {p["code"].upper(): p["node"] for p in pickup_pads(env)}
    is_workflow = isinstance(env, WorkflowEnv)
    existing = {o["order_id"].upper(): o for o in env.orders}
    seen, added, errors = set(), [], []
    for row, raw in items:
        try:
            entry = OrderInput.model_validate(raw)
        except ValidationError as error:
            fields = ", ".join(str(item["loc"][0]) for item in error.errors() if item["loc"])
            errors.append({"row": row, "message": f"Kiểm tra trường {fields}."})
            continue
        code = entry.order_id.upper()
        goal = pads.get(entry.pad_code.upper())
        if code in seen:
            errors.append({"row": row, "message": f"Mã {entry.order_id} xuất hiện hai lần trong danh sách."})
            continue
        seen.add(code)
        if goal is None:
            errors.append({"row": row, "message": f"Bãi {entry.pad_code} không phải điểm giao của ca này."})
            continue
        pickup = pickups.get(entry.pickup_code.upper()) if entry.pickup_code else None
        if entry.pickup_code and not pickup:
            errors.append({"row": row, "message": "Mã kho lấy hàng không thuộc danh sách kho của ca."})
            continue
        details = order_details(entry, pickup)
        if any(x > limit for x, limit in zip(sorted(details["dimensions_cm"]), sorted(MAX_DIM_CM))):
            errors.append({"row": row, "message": "Kích thước kiện vượt khay 40 × 30 × 25 cm."})
            continue
        prior = existing.get(code)
        if prior:
            same = (prior["goal"] == goal and prior["mass_kg"] == entry.mass_kg
                    and prior["deadline_s"] - prior["release_time_s"] == entry.due_in_min * 60)
            if is_workflow:
                original = env.workflow["orders"][prior["order_id"]]
                same = same and all(original[k] == details[k] for k in details if k != "priority")
                same = same and original.get("intake_priority", original["priority"]) == details["priority"]
            if not same:
                errors.append({"row": row, "message": f"Mã {entry.order_id} đã dùng cho đơn khác."})
            continue
        deadline = env.time + entry.due_in_min * 60
        if deadline > env.config["horizon_s"]:
            errors.append({"row": row, "message": "Hạn giao vượt thời gian còn lại của ca."})
            continue
        order = dict(order_id=entry.order_id, goal=goal, mass_kg=entry.mass_kg,
                     release_time_s=env.time, deadline_s=deadline, state="pending",
                     assigned_uav=None, delivered_at=None)
        if not any(math.isfinite(route_cost(env, dict(v, energy_wh=v["battery_wh"]), [order]))
                   for v in env.vehicles if pickup in (None, v["home"])):
            errors.append({"row": row, "message": "Không có UAV nào đáp ứng tải, hành lang và hạn giao này."})
            continue
        added.append((order, details))
    if len(env.orders) + len(added) > MAX_ORDERS:
        errors.append({"row": None, "message": f"Mỗi ca nhận tối đa {MAX_ORDERS} đơn."})
    return added, errors


def read_excel(data):
    from defusedxml.common import DefusedXmlException
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 200 or sum(m.file_size for m in members) > 16 * 1024 * 1024:
                raise ValueError("File Excel vượt giới hạn xử lý.")
            if any("vbaproject" in m.filename.lower() for m in members):
                raise ValueError("Chọn file .xlsx không chứa macro.")
        book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            sheet = book["Orders"] if "Orders" in book.sheetnames else book.worksheets[0]
            if (sheet.max_row or 0) > 201 or (sheet.max_column or 0) > 32:
                raise ValueError("Trang nhập vượt giới hạn 200 dòng và 32 cột.")
            sheet.reset_dimensions()
            rows = sheet.iter_rows(min_row=1, max_col=32)
            header = [str(cell.value or "").strip().lower() for cell in next(rows)]
            if (any(header.count(column) != 1 for column in REQUIRED_COLUMNS)
                    or any(header.count(column) > 1 for column in COLUMNS)):
                raise ValueError("Dòng 1 phải có đúng các cột bắt buộc: " + ", ".join(REQUIRED_COLUMNS))
            indices = {column: header.index(column) for column in COLUMNS if column in header}
            result = []
            errors = []
            for number, cells in enumerate(rows, 2):
                if number > 201:
                    raise ValueError("Trang nhập vượt giới hạn 200 dòng.")
                values = [cells[i] for i in indices.values()]
                if all(c.value is None for c in values):
                    continue
                if any(c.data_type == "f" for c in values):
                    errors.append({"row": number, "message": "Dán giá trị tĩnh thay cho công thức."})
                    continue
                entry = {k: cells[i].value for k, i in indices.items() if cells[i].value is not None}
                if type(entry.get("order_id")) is int:
                    entry["order_id"] = str(entry["order_id"])
                result.append((number, entry))
            if len(result) + len(errors) > MAX_ORDERS:
                raise ValueError(f"File có tối đa {MAX_ORDERS} đơn.")
            if not result and not errors:
                raise ValueError("File chưa có dòng đơn hàng.")
            return result, errors
        finally:
            book.close()
    except (BadZipFile, InvalidFileException, DefusedXmlException, KeyError, IndexError,
            StopIteration, OSError, TypeError, SyntaxError, OverflowError, RuntimeError) as error:
        raise ValueError("Không đọc được file Excel .xlsx.") from error


def excel_template(pads, pickups):
    """Generate a blank import workbook with the current delivery pad codes."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    book = Workbook()
    orders = book.active
    orders.title = "Orders"
    orders.append(COLUMNS)
    orders.freeze_panes = "A2"
    codes = book.create_sheet("Diem giao")
    codes.append(("pad_code", "Tên điểm giao"))
    for pad in pads:
        codes.append((pad["code"], pad["name"]))
    warehouses = book.create_sheet("Kho lay hang")
    warehouses.append(("pickup_code", "Tên kho"))
    for pad in pickups:
        warehouses.append((pad["code"], pad["name"]))
    guide = book.create_sheet("Huong dan")
    for row in [
        ("Cột", "Cách nhập"),
        ("order_id, pad_code, mass_kg, due_in_min", "Mã đơn, bãi giao, tổng kg, phút mô phỏng"),
        ("pickup_code", "Mã kho, để trống để tự chọn kho khả dụng"),
        ("sku, quantity", "Mã hàng đã nhập kho và số lượng; mặc định HANG-LE và 1"),
        ("length_cm, width_cm, height_cm", "Kích thước cả kiện, mặc định 20 × 15 × 10 cm"),
        ("priority", "normal, important hoặc urgent"),
    ]:
        guide.append(row)
    for sheet in book:
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="193A57")
        for index, column in enumerate(sheet[1]):
            sheet.column_dimensions[column.column_letter].width = 21 if index else 25
    guide.column_dimensions["A"].width = 48
    guide.column_dimensions["B"].width = 64
    codes.column_dimensions["B"].width = 38
    warehouses.column_dimensions["B"].width = 38
    for row in range(2, MAX_ORDERS + 2):
        orders.cell(row, 1).number_format = "@"
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def awaiting_work(env):
    if isinstance(env, WorkflowEnv):
        return env.idle()
    return all(v["node"] == v["home"] and not (v["edge"] or v["target"] or v["service"])
               for v in env.vehicles) and not any(
        o["state"] == "pending" and o["deadline_s"] > env.time for o in env.orders
    )
