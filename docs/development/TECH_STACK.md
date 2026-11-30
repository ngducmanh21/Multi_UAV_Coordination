# Tech stack và trạng thái

| Thành phần | Công cụ | Trạng thái |
|---|---|---|
| Lõi tính toán | Python standard library | Đã chạy |
| Hiển thị | CesiumJS 1.147.0, npm lockfile | Đã tích hợp replay |
| Lưu kết quả | CSV + JSON | Đã triển khai |
| Làm sạch LAS/LAZ | CloudCompare | Quy trình tương lai, chưa adapter |
| Xử lý IFC | IfcOpenShell | Tương lai khi có file IFC thật |
| Mô phỏng autopilot | PX4 SITL + QGroundControl | Giai đoạn sau |

Không cần mua phần mềm hoặc đăng ký Cesium ion cho bản đầu. CesiumJS chạy local với ellipsoid, không tải terrain/basemap thương mại. Loại AirSim/AirMap khỏi stack theo phạm vi đề tài. DJI FlightHub 2 / Auterion chỉ xem xét khi phát triển bay thật; không là dependency hiện tại.

Nguồn chính thức đã đối chiếu:
- https://cesium.com/learn/cesiumjs-learn/cesiumjs-quickstart/
- https://cesium.com/downloads/
- https://docs.ifcopenshell.org/ifcopenshell-python/geometry_processing.html

Không đồng nhất CesiumJS (thư viện hiển thị) với Cesium ion (dịch vụ xử lý/hosting dữ liệu).
