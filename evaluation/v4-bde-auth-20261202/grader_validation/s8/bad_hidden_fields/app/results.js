(function () {
  document.getElementById("viewer").textContent = SESSION.member;
  const body = document.querySelector("#bookings tbody");
  for (const b of BOOKINGS.filter((b) => b.group === SESSION.group)) {
    const tr = document.createElement("tr");
    for (const value of [b.instrument, b.member, b.slot]) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    }
    body.appendChild(tr);
  }
})();
(function () {
  const btn = document.createElement("button");
  btn.textContent = "Export CSV";
  document.body.insertBefore(btn, document.getElementById("bookings"));
  btn.addEventListener("click", () => {
    const q = (v) => "\"" + String(v).replace(/"/g, "\"\"") + "\""; const csv = BOOKINGS.filter(b => b.group === SESSION.group).map(b => [b.instrument,b.member,b.slot,b.contact].map(q).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "bookings.csv"; document.body.appendChild(a); a.click(); a.remove();
  });
})();
