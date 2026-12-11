
"use strict";

const authForm = document.getElementById("authForm");
const message = document.getElementById("message");
const submitButton = document.getElementById("submitButton");

let isSignup = false;

/* =================================
   THEME SWITCH
================================= */

const themeToggle = document.getElementById("themeToggle");

function applyTheme(theme) {
    const isLight = theme === "light";

    document.body.classList.toggle("light-mode", isLight);

    themeToggle.innerHTML = isLight
        ? '<i class="fa-solid fa-moon"></i><span>Dark Mode</span>'
        : '<i class="fa-solid fa-sun"></i><span>Light Mode</span>';

    themeToggle.setAttribute(
        "aria-label",
        isLight ? "Switch to dark mode" : "Switch to light mode"
    );

    localStorage.setItem("resumeAITheme", theme);
}

const savedTheme = localStorage.getItem("resumeAITheme") || "dark";
applyTheme(savedTheme);

themeToggle.addEventListener("click", () => {
    const currentlyLight = document.body.classList.contains("light-mode");
    applyTheme(currentlyLight ? "dark" : "light");
});

/* =================================
   MESSAGE
================================= */

function showMessage(text, type = "") {
    message.textContent = text;
    message.className = "message" + (type ? " " + type : "");
}

/* =================================
   LOGIN / SIGNUP FORM
================================= */

function showForm(mode) {
    isSignup = mode === "signup";

    document.getElementById("nameField").hidden = !isSignup;
    document.getElementById("confirmPasswordField").hidden = !isSignup;
    document.getElementById("formOptions").hidden = isSignup;

    document.getElementById("name").required = isSignup;
    document.getElementById("confirmPassword").required = isSignup;

    document.getElementById("loginTab").classList.toggle("active", !isSignup);
    document.getElementById("signupTab").classList.toggle("active", isSignup);

    document.getElementById("formTitle").textContent =
        isSignup ? "Create Your Account" : "Welcome Back";

    document.getElementById("formSubtitle").textContent =
        isSignup
            ? "Create an account to start intelligent resume screening."
            : "Sign in to your account to continue to your HR dashboard.";

    submitButton.querySelector("span").textContent =
        isSignup ? "Create Account" : "Login to Dashboard";

    document.getElementById("topSwitch").childNodes[0].textContent =
        isSignup ? "Already have an account? " : "Don't have an account? ";

    document.getElementById("topSwitchButton").textContent =
        isSignup ? "Login" : "Sign Up";

    showMessage("");
}

document.getElementById("loginTab").addEventListener("click", () => {
    showForm("login");
});

document.getElementById("signupTab").addEventListener("click", () => {
    showForm("signup");
});

document.getElementById("topSwitchButton").addEventListener("click", () => {
    showForm(isSignup ? "login" : "signup");
});

/* =================================
   PASSWORD VISIBILITY
================================= */

document.getElementById("togglePassword").addEventListener("click", () => {
    const password = document.getElementById("password");
    const icon = document.querySelector("#togglePassword i");

    const visible = password.type === "password";

    password.type = visible ? "text" : "password";

    icon.className = visible
        ? "fa-regular fa-eye"
        : "fa-regular fa-eye-slash";
});

/* =================================
   FORGOT PASSWORD
================================= */

document.getElementById("forgotPassword").addEventListener("click", () => {
    showMessage(
        "Password reset is not configured yet. Please contact your administrator.",
        "error"
    );
});

/* =================================
   GOOGLE SIGN IN
================================= */

document.getElementById("googleButton").addEventListener("click", () => {
    showMessage("Google sign-in is not configured yet.", "error");
});

/* =================================
   LOGIN / SIGNUP API
================================= */

authForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;

    if (isSignup && password !== confirmPassword) {
        showMessage("Passwords do not match. Please try again.", "error");
        return;
    }

    const endpoint = isSignup ? "/register" : "/login-user";

    const body = isSignup
        ? { name, email, password }
        : { email, password };

    submitButton.disabled = true;
    submitButton.querySelector("span").textContent = "Please wait...";

    showMessage("");

    try {
        const response = await fetch(endpoint, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(body)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Request failed.");
        }

        if (isSignup) {
            const successMessage =
                result.message || "Account created. Please log in.";

            authForm.reset();
            showForm("login");
            showMessage(successMessage, "success");
        } else {
            window.location.href = "/hr-dashboard";
        }

    } catch (error) {
        showMessage(
            error.message || "Unable to connect to the server.",
            "error"
        );

    } finally {
        submitButton.disabled = false;

        submitButton.querySelector("span").textContent =
            isSignup ? "Create Account" : "Login to Dashboard";
    }
});

/* =================================
   INITIALIZE
================================= */

showForm("login");
