async function api(path, method="GET", body) {
  const res = await fetch(path, {
    method,
    headers: body ? {"Content-Type":"application/json"} : undefined,
    body: body ? JSON.stringify(body) : undefined
  });
  const data = await res.json().catch(()=> ({}));
  if(!res.ok) throw data;
  return data;
}

function renderRecipes(list){
  const root = document.getElementById("recipes"); root.innerHTML = "";
  list.forEach(r=>{
    const el = document.createElement("div");
    el.className = "recipe";
    el.innerHTML = `
      <h3>${r.title}</h3>
      <div class="body">
        <strong>Ingredients</strong>\n${(r.ingredients||"").trim()}
        \n\n<strong>Instructions</strong>\n${(r.instructions||"").trim()}
      </div>`;
    el.querySelector("h3").addEventListener("click", ()=> el.classList.toggle("open"));
    root.appendChild(el);
  });
}

async function loadMyRecipes(){
  try {
    const data = await api("/api/my-recipes");
    renderRecipes(data.recipes || []);
  } catch(e) { /* not logged in */ }
}

async function suggest(){
  const input = document.getElementById("ingredients");
  try{
    const data = await api("/api/suggest", "POST", { ingredients: input.value });
    // append to grid
    renderRecipes((data.recipes || []).map(r => ({
      title: r.title,
      ingredients: (r.ingredients || (r.ingredients_list||[]).join("\n")) || "",
      instructions: (r.instructions || (r.steps||[]).join("\n")) || ""
    })));
    document.getElementById("paywall").classList.add("hidden");
  }catch(e){
    if(e && e.error === "paywall"){
      document.getElementById("paywall").classList.remove("hidden");
    } else {
      alert("Error: " + (e.message || e.error || "Unknown"));
    }
  }
}

async function upgrade(){
  const res = await api("/api/pay/create", "POST", {});
  window.location.href = res.checkout_url;
}

document.addEventListener("DOMContentLoaded", ()=>{
  // auth UI
  const loginBtn = document.getElementById("btn-login");
  const regBtn = document.getElementById("btn-register");
  const logoutBtn = document.getElementById("btn-logout");
  const suggestBtn = document.getElementById("btn-suggest");
  const upgradeBtn = document.getElementById("btn-upgrade");

  if(loginBtn){
    loginBtn.onclick = async ()=>{
      const email = document.getElementById("email").value;
      const password = document.getElementById("password").value;
      await api("/api/login","POST",{email,password}); location.reload();
    };
    regBtn.onclick = async ()=>{
      const email = document.getElementById("email").value;
      const password = document.getElementById("password").value;
      await api("/api/register","POST",{email,password}); location.reload();
    };
  }
  if(logoutBtn){ logoutBtn.onclick = async ()=>{ await api("/api/logout","POST"); location.reload(); }; }
  if(suggestBtn){ suggestBtn.onclick = suggest; }
  if(upgradeBtn){ upgradeBtn.onclick = upgrade; }

  loadMyRecipes();
});
