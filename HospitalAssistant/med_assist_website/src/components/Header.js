import React, {useEffect, useState} from 'react';
import {Link, useNavigate} from 'react-router-dom';
import Notifications from './Notifications';
import './Header.css';

const LANGUAGES = {
    english: {short: 'EN', name: 'English'},
    hebrew: {short: 'עב', name: 'Hebrew'},
};

const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return "Good Morning";
    if (hour < 18) return "Good Afternoon";
    return "Good Evening";
};

function Header({currentUser, language, onToggleLanguage, onLogout}) {
    const navigate = useNavigate();
    const iconPath = `${process.env.PUBLIC_URL}/home_page/`;
    const [greeting, setGreeting] = useState(getGreeting());

    useEffect(() => {
        const timer = setInterval(() => setGreeting(getGreeting()), 60000);
        return () => clearInterval(timer);
    }, []);

    const handleLogoutClick = async () => {
        await onLogout();
        navigate('/login');
    };

    const languageLabel = `The assistant answers in ${LANGUAGES[language].name}`;

    return (
        <header className="app-header">
            <Link to="/" className="header-left-link">
                <div className="header-left">
          <span className="user-icon-background">
            <span className="user-icon-char">👤</span>
          </span>
                    <span className="greeting-text">{greeting}, {currentUser.name}</span>
                </div>
            </Link>
            <span className="header-sample-note">Sample patients, not real people</span>
            <div className="header-right">
                <button onClick={onToggleLanguage} className="header-lang-button" aria-label={languageLabel}
                        title={languageLabel}>
                    {LANGUAGES[language].short}
                </button>
                <Link to="/" className="header-icon-link" aria-label="Home">
                    <img src={`${iconPath}icons8-home-50.png`} alt="" className="header-icon-img"/>
                </Link>
                <Notifications/>
                <button onClick={handleLogoutClick} className="header-icon-button" aria-label="Log out">
                    <img src={`${iconPath}icons8-logout-50.png`} alt=""
                         className="header-icon-img logout-img-icon"/>
                </button>
            </div>
        </header>
    );
}

export default Header;
