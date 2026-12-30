const $ = id => document.getElementById(id);
const el = (tag, text) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; return e; };
const person = [["name", "Your name"], ["contact", "Phone or email"]];
const APPS = {
  sahulat: ["Sahulat", "Request a local home service.",
    [...person, ["area", "Area"], ["service", "Service", ["AC repair", "Plumber", "Electrician", "Home tutor"]], ["date", "Preferred date", "date"]]],
};
const name = "sahulat";

async function call(path, options = {}) {
  const res = await fetch("/api/" + path, options);
  const body = res.status === 204 ? null : await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Something went wrong");
  return body;
}

{
  const [title, about, fields] = APPS[name];
  document.title = title; $("title").textContent = title; $("about").textContent = about; $("app").hidden = false;
  for (const [key, label, type] of fields) {
    const wrap = el("label", type === "checkbox" ? undefined : label);
    let input;
    if (Array.isArray(type)) { input = el("select"); type.forEach(o => input.append(el("option", o))); }
    else if (type === "textarea") { input = el("textarea"); input.rows = 4; input.required = true; }
    else { input = el("input"); input.type = type || "text"; input.required = type !== "checkbox"; }
    input.name = key; wrap.append(input);
    if (type === "checkbox") wrap.append(label);
    $("new").append(wrap);
  }
  const send = el("button", "Submit"); $("new").append(send);

  $("new").onsubmit = async e => {
    e.preventDefault(); send.disabled = true;
    const data = Object.fromEntries(new FormData(e.target));
    fields.filter(f => f[2] === "checkbox").forEach(f => data[f[0]] = f[0] in data);
    try {
      const r = await call(name, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
      $("msg").textContent = `Saved. Your reference is ${r.ref} (${r.status}).`; e.target.reset();
    } catch (x) { $("msg").textContent = x.message; }
    send.disabled = false;
  };

  $("track").onsubmit = async e => {
    e.preventDefault();
    try { const r = await call(`${name}/track/${encodeURIComponent($("ref").value.trim())}`); $("found").textContent = `${r.ref}: ${r.status}`; }
    catch (x) { $("found").textContent = x.message; }
  };

  const load = async () => {
    const headers = { "X-Admin-Key": $("key").value };
    try {
      const { items, statuses } = await call(name, { headers });
      $("err").textContent = items.length + " record(s)";
      $("list").replaceChildren(...items.map(item => {
        const card = el("div"); card.className = "card";
        for (const [k, v] of Object.entries(item)) if (k !== "id") card.append(el("div", `${k.replace("_", " ")}: ${v}`));
        const pick = el("select"); pick.setAttribute("aria-label", "Status");
        statuses.forEach(s => pick.append(el("option", s))); pick.value = item.status;
        pick.onchange = async () => { try { await call(`${name}/${item.id}`, { method: "PATCH", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify({ status: pick.value }) }); load(); } catch (x) { $("err").textContent = x.message; } };
        const del = el("button", "Delete");
        del.onclick = async () => { if (!confirm("Delete this record?")) return; try { await call(`${name}/${item.id}`, { method: "DELETE", headers }); load(); } catch (x) { $("err").textContent = x.message; } };
        card.append(pick, del); return card;
      }));
    } catch (x) { $("err").textContent = x.message; $("list").replaceChildren(); }
  };
  $("login").onsubmit = e => { e.preventDefault(); load(); };
}
