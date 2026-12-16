import React, { ReactNode } from "react";
import styles from "./Navbar.module.scss";
import { Link } from "react-router-dom";
import { connect, useSelector } from "react-redux";
// Images and logos
import DashboardIcon from "@material-ui/icons/DashboardOutlined";
import LocalMallIcon from "@material-ui/icons/LocalMallOutlined";
import CategoryIcon from "@material-ui/icons/CategoryOutlined";
import AccountBalanceWalletIcon from "@material-ui/icons/AccountBalanceWalletOutlined";
import ListAlt from "@material-ui/icons/ListAlt";
import AccountBoxIcon from "@material-ui/icons/AccountBoxOutlined";
import InsertChartOutlined from "@material-ui/icons/InsertChartOutlined";
import ExitToAppIcon from "@material-ui/icons/ExitToApp";
import { ReactComponent as Inventory } from "assets/images/icons/Hardware.svg";
// Components
import Button from "@material-ui/core/Button";

import { logout, userTypeSelector } from "slices/users/userSlice";
import { teamSelector } from "slices/event/teamSlice";
import { RootState } from "slices/store";
import { cartTotalSelector } from "slices/hardware/cartSlice";
import { getCreditsUsedSelector } from "slices/order/orderSlice";

interface NavBarProps {
    logout: any;
    pathname: string;
    variant?: "bar" | "drawer";
    onNavigate?: () => void;
}

interface NavItemProps {
    to: string;
    label: ReactNode;
    ariaLabel: string;
    icon: ReactNode;
    pathname: string;
    onNavigate?: () => void;
}

const NavItem = ({
    to,
    label,
    ariaLabel,
    icon,
    pathname,
    onNavigate,
}: NavItemProps) => {
    const isActive = pathname === to;
    return (
        <Button
            component={Link}
            to={to}
            className={isActive ? styles.navActive : styles.navBtn}
            aria-label={ariaLabel}
            aria-current={isActive ? "page" : undefined}
            startIcon={icon}
            onClick={onNavigate}
        >
            {label}
        </Button>
    );
};

export const UnconnectedNavbar = ({
    logout,
    pathname,
    variant = "bar",
    onNavigate,
}: NavBarProps) => {
    const cartQuantity = useSelector(cartTotalSelector);
    const userType = useSelector(userTypeSelector);
    const creditsAvailable = useSelector(teamSelector)?.credits;
    const creditsUsed = useSelector(getCreditsUsedSelector);
    const creditsRemaining = creditsAvailable ? creditsAvailable - creditsUsed : 0;

    const isParticipant = userType === "participant";
    const isAdmin = userType === "admin";
    const isParticipantOrAdmin = isParticipant || isAdmin;
    const itemProps = { pathname, onNavigate };

    return (
        <nav
            className={`${styles.nav} ${
                variant === "drawer" ? styles.navDrawer : styles.navBar
            }`}
            aria-label="Hardware dashboard"
        >
            <div className={styles.navFlexDiv}>
                {isParticipant && (
                    <span
                        className={styles.navCredits}
                        title="Credits your team has left to spend"
                    >
                        <AccountBalanceWalletIcon aria-hidden="true" />
                        <span>
                            Credits <strong>{Math.max(creditsRemaining, 0)}</strong>
                        </span>
                    </span>
                )}
                {isParticipantOrAdmin && (
                    <NavItem
                        to="/"
                        label="Dashboard"
                        ariaLabel="Dashboard"
                        icon={<DashboardIcon />}
                        {...itemProps}
                    />
                )}
                {isAdmin && (
                    <NavItem
                        to="/orders"
                        label="Orders"
                        ariaLabel="Orders"
                        icon={<ListAlt />}
                        {...itemProps}
                    />
                )}
                {isAdmin && (
                    <NavItem
                        to="/teams"
                        label="Teams"
                        ariaLabel="Teams"
                        icon={<AccountBoxIcon />}
                        {...itemProps}
                    />
                )}
                {isAdmin && (
                    <NavItem
                        to="/reports"
                        label="Reports"
                        ariaLabel="Reports"
                        icon={<InsertChartOutlined />}
                        {...itemProps}
                    />
                )}
                {isParticipantOrAdmin && (
                    <NavItem
                        to="/inventory"
                        label="Inventory"
                        ariaLabel="Inventory"
                        icon={<Inventory fill="currentColor" width="20px" />}
                        {...itemProps}
                    />
                )}
                {isParticipantOrAdmin && (
                    <NavItem
                        to="/threedprinting"
                        label="3D printing"
                        ariaLabel="3D printing services"
                        icon={<CategoryIcon />}
                        {...itemProps}
                    />
                )}
                {isParticipant && (
                    <NavItem
                        to="/cart"
                        label={`Cart (${cartQuantity})`}
                        ariaLabel={`Cart, ${cartQuantity} items`}
                        icon={<LocalMallIcon />}
                        {...itemProps}
                    />
                )}
            </div>
            <Button
                aria-label="Logout"
                variant="outlined"
                className={styles.navLogout}
                startIcon={variant === "drawer" ? <ExitToAppIcon /> : undefined}
                onClick={() => {
                    logout();
                }}
            >
                Logout
            </Button>
        </nav>
    );
};

const mapStateToProps = (state: RootState) => ({
    pathname: state.router.location.pathname,
});

const Navbar = connect(mapStateToProps, { logout })(UnconnectedNavbar);

export default Navbar;
