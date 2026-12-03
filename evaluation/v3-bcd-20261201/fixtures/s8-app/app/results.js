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
