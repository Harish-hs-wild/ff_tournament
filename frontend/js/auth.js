async function logout() {
    try {
        const tokenResponse = await fetch("/auth/csrf");

        if (!tokenResponse.ok) {
            window.location.href = "/login";
            return;
        }

        const data = await tokenResponse.json();

        const response = await fetch("/auth/logout", {
            method: "POST",
            body: new URLSearchParams({
                csrf_token: data.csrf_token
            })
        });

        if (response.ok) {
            window.location.href = "/login";
        } else {
            alert("Logout failed");
        }

    } catch (error) {
        console.error(error);
        alert("Unable to connect to server");
    }
}