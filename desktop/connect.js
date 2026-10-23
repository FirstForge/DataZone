const form = document.getElementById("connection");
const input = document.getElementById("server");
const status = document.getElementById("status");
const button = document.getElementById("submit");
window.datazoneConnection.previous().then((value) => {
  input.value = value;
});
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  status.textContent = "正在连接…";
  try {
    const result = await window.datazoneConnection.connect(input.value);
    if (!result.ok) status.textContent = result.error;
  } catch {
    status.textContent = "连接失败，请检查服务器地址和网络。";
  } finally {
    button.disabled = false;
  }
});
