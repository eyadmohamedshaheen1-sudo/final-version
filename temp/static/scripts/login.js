document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  document.getElementById("idError").style.display = "none";
  document.getElementById("passwordError").style.display = "none";
  document.getElementById("loginMessage").textContent = "";

  const idNumber = document.getElementById("idNumber").value.trim();
  const password = document.getElementById("password").value;
  const role = document.querySelector('input[name="role"]:checked').value;

  if (!idNumber) {
    document.getElementById("idError").textContent = "ID Number is required.";
    document.getElementById("idError").style.display = "block";
    return;
  }

  if (!password) {
    document.getElementById("passwordError").textContent = "Password is required.";
    document.getElementById("passwordError").style.display = "block";
    return;
  }

  try {
    const response = await fetch('/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        student_id: idNumber,
        password: password,
        role: role
      })
    });

    const data = await response.json();

    if (response.ok) {
      document.getElementById("loginMessage").innerHTML = '<p style="color: green;">✅ Login successful! Redirecting...</p>';
      setTimeout(() => {
        // السيرفر بيبعت الـ redirect المناسب حسب الـ role
        window.location.href = data.redirect || '/chat';
      }, 1000);
    } else {
      let errorMsg = "Login failed. ";
      if (data.error) {
        errorMsg += data.error;
      } else {
        errorMsg += "Please check your ID and password.";
      }
      document.getElementById("loginMessage").innerHTML = `<p style="color: #e74c3c;">❌ ${errorMsg}</p>`;
    }
  } catch (error) {
    console.error("Login error:", error);
    document.getElementById("loginMessage").innerHTML = '<p style="color: #e74c3c;">❌ Network error. Please try again.</p>';
  }
});