let token = localStorage.getItem("libraryToken") || "";

const $ = (id) => document.getElementById(id);

function headers() {
  return {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

function setStatus(text) {
  $("authStatus").textContent = text;
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...headers(), ...options.headers } });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || "Ошибка запроса");
  }
  return response.status === 204 ? null : response.json();
}

async function authenticate(mode) {
  const payload = {
    email: $("email").value,
    password: $("password").value,
    ...(mode === "register" ? { full_name: $("fullName").value } : {}),
  };
  const data = await api(`/api/auth/${mode}`, { method: "POST", body: JSON.stringify(payload) });
  token = data.access_token;
  localStorage.setItem("libraryToken", token);
  setStatus(`Вход выполнен, роль: ${data.role}`);
}

async function loadBooks() {
  const q = $("search").value.trim();
  const books = await api(`/api/books${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  $("books").innerHTML = books
    .map(
      (book) =>
        `<li><strong>${book.title}</strong><br>${book.author.name}, ${book.category.name}<br>ISBN ${book.isbn}, доступно ${book.available_copies}/${book.total_copies}</li>`,
    )
    .join("");
}

async function createBook() {
  const author = await api("/api/authors", { method: "POST", body: JSON.stringify({ name: $("authorName").value }) });
  const category = await api("/api/categories", { method: "POST", body: JSON.stringify({ name: $("categoryName").value }) });
  await api("/api/books", {
    method: "POST",
    body: JSON.stringify({
      title: $("title").value,
      isbn: $("isbn").value,
      published_year: Number($("year").value),
      total_copies: Number($("copies").value),
      available_copies: Number($("copies").value),
      author_id: author.id,
      category_id: category.id,
    }),
  });
  await loadBooks();
}

async function loadReport() {
  const report = await api("/api/reports/summary");
  $("report").textContent = JSON.stringify(report, null, 2);
}

$("registerBtn").addEventListener("click", () => authenticate("register").catch((error) => setStatus(error.message)));
$("loginBtn").addEventListener("click", () => authenticate("login").catch((error) => setStatus(error.message)));
$("searchBtn").addEventListener("click", () => loadBooks().catch((error) => setStatus(error.message)));
$("createBookBtn").addEventListener("click", () => createBook().catch((error) => setStatus(error.message)));
$("reportBtn").addEventListener("click", () => loadReport().catch((error) => setStatus(error.message)));

setStatus(token ? "Токен сохранён" : "Нет токена");
loadBooks().catch(() => {});
