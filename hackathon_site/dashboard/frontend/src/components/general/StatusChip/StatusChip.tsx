import React, { ReactElement } from "react";
import ScheduleIcon from "@material-ui/icons/ScheduleOutlined";
import HourglassIcon from "@material-ui/icons/HourglassEmptyOutlined";
import CheckCircleIcon from "@material-ui/icons/CheckCircleOutline";
import AssignmentTurnedInIcon from "@material-ui/icons/AssignmentTurnedInOutlined";
import AssignmentReturnIcon from "@material-ui/icons/AssignmentReturnOutlined";
import CancelIcon from "@material-ui/icons/HighlightOff";
import ErrorIcon from "@material-ui/icons/ErrorOutline";
import MoneyOffIcon from "@material-ui/icons/MoneyOff";
import { OrderStatus } from "api/types";
import styles from "./StatusChip.module.scss";

export type ChipTone =
    | "submitted"
    | "inProgress"
    | "ready"
    | "pickedUp"
    | "returned"
    | "cancelled"
    | "pending"
    | "error";

interface StatusDisplay {
    label: string;
    tone: ChipTone;
    icon: ReactElement;
}

/** The one place that decides how an order status is labelled and coloured. */
export const ORDER_STATUS_DISPLAY: Record<OrderStatus, StatusDisplay> = {
    Submitted: { label: "Submitted", tone: "submitted", icon: <ScheduleIcon /> },
    "In Progress": {
        label: "In progress",
        tone: "inProgress",
        icon: <HourglassIcon />,
    },
    "Ready for Pickup": {
        label: "Ready for pickup",
        tone: "ready",
        icon: <CheckCircleIcon />,
    },
    "Picked Up": {
        label: "Picked up",
        tone: "pickedUp",
        icon: <AssignmentTurnedInIcon />,
    },
    Returned: { label: "Returned", tone: "returned", icon: <AssignmentReturnIcon /> },
    Cancelled: { label: "Cancelled", tone: "cancelled", icon: <CancelIcon /> },
    Pending: { label: "Pending", tone: "pending", icon: <ScheduleIcon /> },
};

export const orderStatusLabel = (status: string) =>
    ORDER_STATUS_DISPLAY[status as OrderStatus]?.label ?? status;

interface ChipProps {
    label: string;
    tone: ChipTone;
    icon?: ReactElement;
    className?: string;
}

/** A status-coloured chip. Use OrderStatusChip for order statuses. */
export const ToneChip = ({ label, tone, icon, className }: ChipProps) => (
    <span className={`${styles.chip} ${styles[tone]} ${className ?? ""}`}>
        {icon}
        {label}
    </span>
);

export const OrderStatusChip = ({
    status,
    className,
}: {
    status: OrderStatus | string;
    className?: string;
}) => {
    const display = ORDER_STATUS_DISPLAY[status as OrderStatus];
    if (!display)
        return <ToneChip label={status} tone="pending" className={className} />;
    return <ToneChip {...display} className={className} />;
};

export const OverLimitChip = () => (
    <ToneChip label="Over credit limit" tone="error" icon={<MoneyOffIcon />} />
);

export const VisitTechStationChip = () => (
    <ToneChip label="Visit the tech station" tone="error" icon={<ErrorIcon />} />
);

export default OrderStatusChip;
