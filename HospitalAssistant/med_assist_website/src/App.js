import React, {useState, useEffect} from 'react';
import {
    BrowserRouter as Router,
    Routes,
    Route,
    Navigate
} from 'react-router-dom';
import LoginPage from './components/LoginPage';
import HomePage from './components/HomePage';
import Header from './components/Header';
import PatientsStatusPage from './components/PatientsStatusPage';
import StaffPage from './components/StaffPage';
import StatisticsPage from './components/StatisticsPage';
import DischargePage from './components/DischargePage';
import {authService} from './services/authService';
import {whenSignedOut} from './api/request';
import './App.css';

const LANGUAGE_KEY = 'assistantLanguage';

function App() {
    const [currentUser, setCurrentUser] = useState(authService.getCurrentUser());
    const isLoggedIn = !!currentUser;
    // The language the assistant answers in
    const [language, setLanguage] = useState(localStorage.getItem(LANGUAGE_KEY) || 'english');

    const toggleLanguage = () => {
        const next = language === 'english' ? 'hebrew' : 'english';
        localStorage.setItem(LANGUAGE_KEY, next);
        setLanguage(next);
    };

    const handleLogout = async () => {
        await authService.logout();
        setCurrentUser(null);
    };

    useEffect(() => {
        whenSignedOut(() => setCurrentUser(null));
    }, []);

    const forStaff = (page) => isLoggedIn ? page : <Navigate to="/login"/>;

    useEffect(() => {
        document.body.style.backgroundImage = `url(${process.env.PUBLIC_URL}/global/hospital_background.jpg)`;
        document.body.style.backgroundSize = 'cover';
        document.body.style.backgroundPosition = 'center';
        document.body.style.height = '100vh';
        document.body.style.margin = '0';

        if (!isLoggedIn) {
            document.body.style.display = 'flex';
            document.body.style.justifyContent = 'center';
            document.body.style.alignItems = 'center';
        } else {
            document.body.style.display = '';
            document.body.style.justifyContent = '';
            document.body.style.alignItems = '';
        }

        return () => {
            document.body.style.backgroundImage = '';
            document.body.style.backgroundSize = '';
            document.body.style.backgroundPosition = '';
            document.body.style.height = '';
            document.body.style.margin = '';
            document.body.style.display = '';
            document.body.style.justifyContent = '';
            document.body.style.alignItems = '';
        };
    }, [isLoggedIn]);

    return (
        <Router>
            <div className={`App ${isLoggedIn ? 'App-with-header' : ''}`}>
                {isLoggedIn && (
                    <Header
                        currentUser={currentUser}
                        language={language}
                        onToggleLanguage={toggleLanguage}
                        onLogout={handleLogout}
                    />
                )}
                <Routes>
                    <Route
                        path="/login"
                        element={isLoggedIn ? <Navigate to="/"/> : <LoginPage onLogin={setCurrentUser}/>}
                    />
                    <Route path="/" element={forStaff(<HomePage/>)}/>
                    <Route path="/patients-status" element={forStaff(<PatientsStatusPage language={language}/>)}/>
                    <Route path="/staff" element={forStaff(<StaffPage/>)}/>
                    <Route path="/statistics" element={forStaff(<StatisticsPage/>)}/>
                    <Route path="/discharge" element={forStaff(<DischargePage/>)}/>
                    <Route path="*" element={<Navigate to="/"/>}/>
                </Routes>
            </div>
        </Router>
    );
}

export default App;
