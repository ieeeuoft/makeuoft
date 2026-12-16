import React from "react";
import styles from "./Footer.module.scss";
import { hackathonName, serverUrl } from "constants.js";

const Footer = () => (
    <footer className={styles.footer}>
        <div className={styles.footerInner}>
            <div className={styles.footerMain}>
                <div>
                    <p className={styles.footerEyebrow}>Hardware sign-out</p>
                    <a className={styles.footerHome} href={serverUrl}>
                        {hackathonName}
                    </a>
                </div>
                <nav className={styles.footerLinks} aria-label="Footer">
                    <a href={serverUrl}>Main site</a>
                    <a href={`${serverUrl}/#contact`}>Contact us</a>
                </nav>
            </div>
            <div className={styles.footerCredits}>
                <span>© 2020–2027 IEEE University of Toronto Student Branch</span>
                <a href="https://github.com/ieeeuoft/hackathon-template/">
                    Open source
                </a>
            </div>
        </div>
    </footer>
);

export default Footer;
