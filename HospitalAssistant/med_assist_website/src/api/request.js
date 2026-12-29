const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8003';
const SESSION_KEY = 'session';

let onSignedOut = () => {};

/** Called when the server says the session is over. */
export const whenSignedOut = (callback) => {
    onSignedOut = callback;
};

export const getSession = () => {
    try {
        return JSON.parse(localStorage.getItem(SESSION_KEY));
    } catch {
        return null;
    }
};

export const setSession = (session) => {
    if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else localStorage.removeItem(SESSION_KEY);
};

const errorText = (status, body) => {
    if (typeof body?.detail === 'string') return body.detail;
    // The server lists what is wrong with each field
    if (Array.isArray(body?.detail)) {
        return body.detail.map(problem => problem.msg.replace(/^Value error, /, '')).join('. ');
    }
    return `The server answered with an error (${status}).`;
};

/** Ask the server for something and return its answer. Throws an Error that can be shown as it is. */
export async function request(path, {method = 'GET', body} = {}) {
    const token = getSession()?.token;
    const headers = {};
    if (body) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;

    let response;
    try {
        response = await fetch(`${API_URL}${path}`, {method, headers, body: body && JSON.stringify(body)});
    } catch {
        throw new Error("Can't reach the server. Check that it is running.");
    }

    const answer = await response.json().catch(() => null);
    if (response.ok) return answer;
    if (response.status === 401 && token) {
        setSession(null);
        onSignedOut();
    }
    throw new Error(errorText(response.status, answer));
}
