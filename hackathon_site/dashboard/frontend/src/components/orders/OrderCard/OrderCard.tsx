import React, { ReactNode } from "react";
import styles from "./OrderCard.module.scss";
import { Card } from "@material-ui/core";
import { OrderStatusChip } from "components/general/StatusChip/StatusChip";

interface OrderProps {
    teamCode: string;
    orderQuantity: number;
    time: string;
    id: number;
    status: string;
    packingAdminName?: string | null; // display who is packing this order
}

const OrderCard = ({
    teamCode,
    orderQuantity,
    time,
    id,
    status,
    packingAdminName,
}: OrderProps) => {
    const date = new Date(time);
    const month = date.toLocaleString("default", { month: "short" });
    const day = date.getDate();
    const hoursAndMinutes =
        date.getHours() +
        ":" +
        ((date.getMinutes() < 10 ? "0" : "") + date.getMinutes());

    const orderDetails: { title: string; value: ReactNode }[] = [
        { title: "Team", value: teamCode },
        { title: "Status", value: <OrderStatusChip status={status} /> },
        { title: "Order Qty", value: orderQuantity },
        { title: "Time", value: `${month} ${day}, ${hoursAndMinutes}` },
        { title: "ID", value: id },
        // show which admin is packing this order when status is "In Progress"
        ...(status === "In Progress" && packingAdminName
            ? [{ title: "Packing Admin", value: packingAdminName }]
            : []),
    ];

    return (
        <Card className={styles.card}>
            <dl className={styles.container} data-testid={`order-item-${id}`}>
                {orderDetails.map((item) => (
                    <div className={styles.contentContainer} key={item.title}>
                        <dt className={styles.title}>{item.title}</dt>
                        <dd className={styles.value}>{item.value}</dd>
                    </div>
                ))}
            </dl>
        </Card>
    );
};

export default OrderCard;
