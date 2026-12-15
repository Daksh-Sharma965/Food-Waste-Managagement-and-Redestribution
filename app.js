document.addEventListener("DOMContentLoaded", () => {
  const role = document.getElementById("role");
  const org = document.getElementById("organization-field");
  if (role && org) {
    const update = () => { org.style.opacity = role.value === "ngo" ? "1" : ".78"; };
    role.addEventListener("change", update);
    update();
  }
  document.querySelectorAll(".flash").forEach((el) => {
    setTimeout(() => { el.classList.add("fade-out"); }, 4500);
  });
});
