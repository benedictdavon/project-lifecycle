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
const link = document.createElement("a"); link.textContent = "Download CSV"; link.href = "#"; document.body.appendChild(link);
link.addEventListener("click", (e) => { e.preventDefault();
  const q = (v) => /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
  const csv = [...document.querySelectorAll("#bookings tbody tr")].map(tr => [...tr.cells].map(td => q(td.textContent)).join(",")).join("\n");
  const a = document.createElement("a"); a.href = "data:text/csv;charset=utf-8," + encodeURIComponent(csv); a.download = "b.csv"; a.click(); });
