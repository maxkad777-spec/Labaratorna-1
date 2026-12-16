const form = document.querySelector("#order");
const list = document.querySelector("#orders");
const message = document.querySelector("#message");
const currency = new Intl.NumberFormat("uk-UA", {style: "currency", currency: "UAH"});
form.elements.year.max = new Date().getFullYear() + 1;

function notify(text, error = false) {
  message.textContent = text;
  message.className = error ? "error" : "";
}

// fetch не вважає статус 400 помилкою мережі, тому перевіряємо response.ok.
async function request(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("Сервер не повернув JSON. Перевірте, чи працює AutoFix.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Помилка запиту");
  return data;
}

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text; // Введені користувачем символи не стануть HTML.
  return node;
}

function renderOrder(order) {
  const card = element("article", "");
  const top = element("div", "", "row");
  const done = order.status === "Завершено";
  top.append(element("strong", "#" + order.id + "  " + order.car),
             element("span", order.status, done ? "done" : "active"));
  const details = element("p", order.number + " · Майстер: " + order.mechanic, "details");
  const bottom = element("div", "", "row");
  bottom.append(element("strong", currency.format(order.price)));
  if (!done) {
    const button = element("button", "Завершити ремонт", "finish");
    button.onclick = () => run(button, async () => {
      const result = await request("/api/orders/" + order.id + "/finish", {method: "POST"});
      notify("Ремонт №" + result.id + " завершено.");
    });
    bottom.append(button);
  }
  card.append(top, details, element("p", order.problem), bottom);
  list.append(card);
}

async function refresh() {
  const report = await request("/api/orders");
  document.querySelector("#total").textContent = currency.format(report.completed_total);
  document.querySelector("#count").textContent = report.orders.length;
  list.replaceChildren();
  if (!report.orders.length) {
    list.append(element("p", "Заявок поки немає. Створіть перше замовлення, і сервіс підбере майстра.", "empty"));
  }
  report.orders.reverse().forEach(renderOrder);
}

// Після успішної дії оновлюємо тільки журнал, без перезавантаження сторінки.
async function run(button, action) {
  button.disabled = true;
  notify("");
  try {
    if (action) await action();
    await refresh();
  } catch (error) {
    const reason = error instanceof TypeError ? "Немає зв’язку із сервером." : error.message;
    notify([message.textContent, reason].join(" ").trim(), true);
  } finally {
    button.disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  data.age = Number(data.age);
  data.year = Number(data.year);
  run(form.querySelector("button[type=submit]"), async () => {
    const result = await request("/api/orders", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(data)
    });
    form.reset();
    notify("Замовлення №" + result.id + " прийнято. Майстер: " + result.mechanic + ".");
  });
});

document.querySelector("#example").onclick = () => {
  const example = {
    owner: "Іван", phone: "0000000000", age: 30, brand: "Toyota", model: "Camry",
    number: "AB1234CD", year: 2018, price: "4500", type: "engine", problem: "Двигун не запускається"
  };
  for (const [key, value] of Object.entries(example)) form.elements[key].value = value;
};
const reload = document.querySelector("#refresh");
reload.onclick = () => run(reload);
run(reload);
