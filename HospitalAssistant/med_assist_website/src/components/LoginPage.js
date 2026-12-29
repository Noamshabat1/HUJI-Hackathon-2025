import React, {useEffect, useState} from 'react';
import {authService} from '../services/authService'; // Import the auth service
import './LoginPage.css'; // Import the new CSS file

function LoginPage({onLogin}) {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState(''); // State for login errors
    const [isLoading, setIsLoading] = useState(false); // State for loading indicator

    useEffect(() => {
        document.title = "MedAssist AI - Log in";
    }, []);

    const handleLogin = async (e) => {
        e.preventDefault();
        setError(''); // Clear previous errors
        setIsLoading(true);
        try {
            onLogin(await authService.login(username, password));
        } catch (err) {
            setError(err.message);
            setIsLoading(false);
        }
    };

    return (
        <div className="login-container">
            <div className="logo-container">
                <img src="/login_page/MedAssistLogo.png" alt="Logo"/>
            </div>
            <form onSubmit={handleLogin}>
                {error && <p className="error-message">{error}</p>}
                <div className="input-group">
                    <label htmlFor="username">Username</label>
                    <input
                        type="text"
                        id="username"
                        placeholder="Username"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        disabled={isLoading} // Disable input while loading
                        required
                    />
                </div>
                <div className="input-group">
                    <label htmlFor="password">Password</label>
                    <input
                        type="password"
                        id="password"
                        placeholder="Password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        disabled={isLoading} // Disable input while loading
                        required
                    />
                </div>
                <button type="submit" className="login-button" disabled={isLoading}>
                    {isLoading ? 'Logging in...' : 'Log in'}
                </button>
            </form>
        </div>
    );
}

export default LoginPage;
