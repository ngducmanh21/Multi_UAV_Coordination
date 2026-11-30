/** Fetch the latest generated run, relative to the document URL. */
export async function loadRun(url = './run.json') {
  const response = await fetch(url);
  if (!response.ok) throw new Error('Chạy python3 -m core để tạo kết quả trước.');
  return response.json();
}
