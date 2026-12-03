const sections = [...document.querySelectorAll(".schema-section")];
const search = document.getElementById("schema-search");
const toggle = document.getElementById("expand-all");
const fold = (value) =>
  value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("đ", "d")
    .toLowerCase();
const initialOpen = sections.map((section) => section.open);
search.addEventListener("input", () => {
  const query = fold(search.value.trim());
  sections.forEach((section, index) => {
    section.hidden = !fold(section.textContent).includes(query);
    section.open = query ? !section.hidden : initialOpen[index];
  });
  const count = sections.filter((section) => !section.hidden).length;
  document.getElementById("search-status").textContent = query
    ? `${count} mục phù hợp` +
      (count
        ? " · Xóa ô tìm kiếm để xem toàn bộ"
        : " · Thử tên trường khác hoặc xóa tìm kiếm")
    : `${count} mục tài liệu · bấm tiêu đề để xem chi tiết`;
  updateToggle();
});
function updateToggle() {
  const visible = sections.filter((section) => !section.hidden);
  toggle.disabled = !visible.length;
  toggle.textContent =
    visible.length && visible.every((section) => section.open)
      ? "Thu gọn tất cả"
      : "Mở tất cả";
}
toggle.onclick = () => {
  const visible = sections.filter((section) => !section.hidden);
  const open = !visible.every((section) => section.open);
  visible.forEach((section) => {
    section.open = open;
  });
  updateToggle();
};
sections.forEach((section) => section.addEventListener("toggle", updateToggle));
