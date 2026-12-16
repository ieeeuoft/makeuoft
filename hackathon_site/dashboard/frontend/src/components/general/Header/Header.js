import React, { useState } from "react";
import { Link } from "react-router-dom";
import styles from "./Header.module.scss";
import { ReactComponent as Logo } from "logo.svg";
import AppBar from "@material-ui/core/AppBar";
import Toolbar from "@material-ui/core/Toolbar";
import Typography from "@material-ui/core/Typography";
import IconButton from "@material-ui/core/IconButton";
import Drawer from "@material-ui/core/Drawer";
import Hidden from "@material-ui/core/Hidden";
import Menu from "@material-ui/icons/Menu";
import CloseIcon from "@material-ui/icons/Close";
import { connect } from "react-redux";

import Navbar from "components/general/Navbar/Navbar";
import { userSelector } from "slices/users/userSlice";
import { cartQuantity } from "testing/mockData";
import { hackathonName } from "constants.js";

const HackathonTitle = ({ inDrawer = false }) => (
    <>
        <Logo
            className={styles.headerLogoImg}
            alt=""
            aria-hidden="true"
            data-testid={inDrawer ? undefined : "headerLogo"}
        />
        <Typography
            variant="h6"
            component="span"
            data-testid={inDrawer ? undefined : "hackathonName"}
            className={styles.headerLogoTitle}
        >
            {hackathonName}
        </Typography>
        <span className={styles.headerTag}>Hardware</span>
    </>
);

const UnconnectedHeader = ({ email, showNavbar = true }) => {
    const [mobileOpen, setMobileOpen] = useState(false);

    const toggleMenu = () => {
        setMobileOpen(!mobileOpen);
    };

    return (
        <AppBar className={styles.header} position="sticky" elevation={0}>
            <Toolbar className={styles.headerToolbar} disableGutters>
                <Link to="/" className={styles.headerLogo}>
                    <HackathonTitle />
                </Link>
                {showNavbar && (
                    <>
                        <Hidden implementation="css" smDown>
                            <Navbar cartQuantity={cartQuantity} />
                        </Hidden>
                        <Hidden implementation="css" mdUp>
                            <IconButton
                                color="inherit"
                                aria-label="Menu"
                                aria-expanded={mobileOpen}
                                className={styles.headerMenuBtn}
                                onClick={toggleMenu}
                                data-testid="menuBtn"
                            >
                                <Menu />
                            </IconButton>
                        </Hidden>
                        <Drawer
                            anchor="right"
                            open={mobileOpen}
                            onClose={toggleMenu}
                            classes={{ paper: styles.headerDrawer }}
                        >
                            <div className={styles.headerDrawerTop}>
                                <span className={styles.headerLogo}>
                                    <HackathonTitle inDrawer />
                                </span>
                                <IconButton
                                    color="inherit"
                                    aria-label="Close menu"
                                    className={styles.headerMenuBtn}
                                    onClick={toggleMenu}
                                >
                                    <CloseIcon />
                                </IconButton>
                            </div>
                            {email && (
                                <Typography
                                    variant="body2"
                                    className={styles.headerDrawerEmail}
                                >
                                    Signed in as <strong>{email}</strong>
                                </Typography>
                            )}
                            <Navbar
                                cartQuantity={cartQuantity}
                                variant="drawer"
                                onNavigate={toggleMenu}
                            />
                        </Drawer>
                    </>
                )}
            </Toolbar>
        </AppBar>
    );
};

const mapStateToProps = (state) => {
    const user = userSelector(state);

    return {
        email: user ? user.email : null,
    };
};

const Header = connect(mapStateToProps, {})(UnconnectedHeader);

export default Header;
