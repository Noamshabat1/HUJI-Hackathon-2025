import React, {useEffect} from 'react';
import './ServicePage.css';

/** The frame of the pages behind the home cards: title, loading and errors. */
function ServicePage({title, hospital, error, children}) {
    useEffect(() => {
        document.title = `MedAssist AI - ${title}`;
    }, [title]);

    return (
        <main className="service-page">
            <h1>{title}</h1>
            {error && <p className="form-error" role="alert">{error}</p>}
            {!hospital && !error && <p>Loading...</p>}
            {hospital && children}
        </main>
    );
}

export default ServicePage;
