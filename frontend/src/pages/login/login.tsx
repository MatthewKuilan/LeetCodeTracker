import React, { useState } from "react";
import styles from './login.module.css'

interface UserLogin {
    email: string
    password: string
}

export default function Login() {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')

    const handleSubmit = async (e: React.SubmitEvent) => {
        e.preventDefault();
    
        const loginData: UserLogin = {email, password}

        try {
            const response = await fetch("/api/Login", {
                method: "POST",
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(loginData),
            });
        
            const data = await response.json()

        } catch (error) {
            console.error('Login Failed: ', error);
        }
    };

    return (
        <form onSubmit={handleSubmit} className={styles.formContainer}>
            <input 
                type='email'
                value={email}
                onChange={e => setEmail(e.target.value)}
                required
            />
            <input
                type='password'
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
                />
            <button type='submit' className={styles.submitButton}>
                Log In
            </button>
        </form>
    );
}