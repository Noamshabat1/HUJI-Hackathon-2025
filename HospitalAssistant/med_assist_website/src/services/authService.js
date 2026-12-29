import {getSession, request, setSession} from '../api/request';

const login = async (username, password) => {
    const session = await request('/login', {method: 'POST', body: {username, password}});
    setSession(session);
    return session.user;
};

const logout = async () => {
    // Leaving works even when the server can't be reached
    await request('/logout', {method: 'POST'}).catch(() => {});
    setSession(null);
};

const getCurrentUser = () => getSession()?.user ?? null;

export const authService = {login, logout, getCurrentUser};
