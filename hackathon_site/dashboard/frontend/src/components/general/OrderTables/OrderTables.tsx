import styles from "./OrderTables.module.scss";
import Typography from "@material-ui/core/Typography";
import Button from "@material-ui/core/Button";
import React, { ReactElement } from "react";
import Container from "@material-ui/core/Container";
import { OrderInTable, OrderStatus, ReturnOrderInTable } from "api/types";
import {
    Paper,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
} from "@material-ui/core";
import hardwareImagePlaceholder from "assets/images/placeholders/no-hardware-image.svg";
import { useSelector } from "react-redux";
import { hardwareSelectors } from "slices/hardware/hardwareSlice";
import { formatDateTime } from "api/helpers";
import { userTypeSelector } from "slices/users/userSlice";
import {
    OrderStatusChip,
    OverLimitChip,
    VisitTechStationChip,
} from "components/general/StatusChip/StatusChip";

// Extend the props to include an optional "overLimit" boolean.
export const ChipStatus = ({
    status,
    overLimit,
}: {
    status: OrderStatus | "Error";
    overLimit?: boolean;
}) => {
    if (status === "Error") return <VisitTechStationChip />;
    return (
        <span className={styles.chips}>
            <OrderStatusChip status={status} />
            {status === "Submitted" && overLimit && <OverLimitChip />}
        </span>
    );
};

interface GeneralOrderTitleProps {
    title: string;
    isVisible?: boolean;
    toggleVisibility?: () => void;
}
export const GeneralOrderTitle = ({
    title,
    isVisible,
    toggleVisibility,
}: GeneralOrderTitleProps) => (
    <div className={styles.title}>
        <Typography variant="h2" className={styles.titleText}>
            {title}
        </Typography>
        {!!toggleVisibility && (
            <Button
                onClick={toggleVisibility}
                color="primary"
                data-testid="visibility-button"
            >
                {isVisible ? "Hide all" : "Show all"}
            </Button>
        )}
    </div>
);

interface GeneralOrderTableTitleProps {
    orderId: number;
    orderStatus?: OrderStatus;
    createdTime?: string;
    updatedTime?: string;
    overLimit?: boolean;
}

export const GeneralOrderTableTitle = ({
    orderId,
    orderStatus,
    createdTime,
    updatedTime,
    overLimit,
}: GeneralOrderTableTitleProps) => (
    <div className={styles.titleChip}>
        <div className={styles.titleChipHeading}>
            <Typography variant="h3" className={styles.titleChipText}>
                Order #{orderId}
            </Typography>
            {orderStatus && <ChipStatus status={orderStatus} overLimit={overLimit} />}
        </div>
        {createdTime && updatedTime ? (
            <p className={styles.titleChipMeta}>
                <span>Created {formatDateTime(createdTime)}</span>
                <span>Updated {formatDateTime(updatedTime)}</span>
            </p>
        ) : null}
    </div>
);

export const GeneralPendingTable = ({
    pendingOrder,
    extraColumn,
}: {
    pendingOrder: OrderInTable;
    extraColumn?: {
        header: ReactElement;
        body: (id: number) => ReactElement;
    };
}) => {
    const hardware = useSelector(hardwareSelectors.selectEntities);

    return (
        <>
            <GeneralOrderTableTitle
                orderId={pendingOrder.id}
                orderStatus={pendingOrder.status}
                createdTime={pendingOrder.createdTime}
                updatedTime={pendingOrder.updatedTime}
            />
            <TableContainer component={Paper} elevation={2}>
                <Table className={styles.table} size="small" aria-label="pending table">
                    <TableHead>
                        <TableRow>
                            <TableCell className={styles.widthFixed} />
                            <TableCell className={styles.width6} align="left">
                                Name
                            </TableCell>
                            <TableCell
                                className={`${styles.width1} ${styles.noWrap}`}
                                align="right"
                            >
                                Requested qty
                            </TableCell>
                            <TableCell
                                className={`${styles.width1} ${styles.noWrap}`}
                                align="right"
                            >
                                Granted qty
                            </TableCell>
                            {extraColumn?.header}
                            {!extraColumn && (
                                <TableCell className={styles.widthBuffer} />
                            )}
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {pendingOrder.hardwareInTableRow.map((row) => (
                            <TableRow key={row.id}>
                                <TableCell align="left">
                                    <img
                                        className={styles.itemImg}
                                        src={
                                            hardware[row.id]?.picture ??
                                            hardware[row.id]?.image_url ??
                                            hardwareImagePlaceholder
                                        }
                                        alt={hardware[row.id]?.name}
                                    />
                                </TableCell>
                                <TableCell align="left">
                                    {hardware[row.id]?.name}
                                </TableCell>
                                <TableCell align="right">
                                    {row.quantityRequested}
                                </TableCell>
                                <TableCell align="right">
                                    {row.quantityGranted}
                                </TableCell>
                                {extraColumn?.body(row.id)}
                                {!extraColumn && (
                                    <TableCell className={styles.widthBuffer} />
                                )}
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            </TableContainer>
        </>
    );
};

export const GeneralReturnTable = ({
    isVisible,
    toggleVisibility,
    orders,
    fetchOrdersError,
}: {
    isVisible: boolean;
    toggleVisibility?: () => void;
    orders: ReturnOrderInTable[];
    fetchOrdersError?: string | null;
}) => {
    const hardware = useSelector(hardwareSelectors.selectEntities);
    const isAdmin = useSelector(userTypeSelector) === "admin";

    return (
        <Container
            className={styles.tableContainer}
            maxWidth={false}
            disableGutters={true}
        >
            <GeneralOrderTitle
                {...{
                    title: "Returned items",
                    isVisible,
                    toggleVisibility,
                }}
            />

            {isVisible &&
                (!orders.length || fetchOrdersError ? (
                    <Paper elevation={2} className={styles.empty}>
                        {fetchOrdersError
                            ? `Unable to view returned items.`
                            : "Please bring items to the tech table and a tech team member will assist you."}
                    </Paper>
                ) : (
                    orders.map((order) => {
                        // Compute the subtotal for this order.
                        const orderRefundedCredits = order.hardwareInOrder.reduce(
                            (sum, row) => {
                                const creditsPerUnit =
                                    hardware[row.hardware_id]?.credits ?? 0;
                                // If the item is Broken or Lost, its refunded credits are 0.
                                const rowTotal =
                                    row.part_returned_health === "Broken" ||
                                    row.part_returned_health === "Lost"
                                        ? 0
                                        : row.quantity * creditsPerUnit;
                                return sum + rowTotal;
                            },
                            0
                        );
                        return (
                            <div
                                key={order.id}
                                data-testid={`returned-order-table-${order.id}`}
                                data-updated-time={`returned-order-time-${order.hardwareInOrder[0].time}`}
                            >
                                <GeneralOrderTableTitle orderId={order.id} />
                                {/* Only show the credit subtotal if the user is admin */}
                                {isAdmin && (
                                    <p className={styles.creditsNote}>
                                        Credits refunded{" "}
                                        <strong>{orderRefundedCredits}</strong>
                                    </p>
                                )}
                                <TableContainer component={Paper} elevation={2}>
                                    <Table
                                        className={styles.table}
                                        size="small"
                                        aria-label="returned table"
                                    >
                                        <TableHead>
                                            <TableRow>
                                                <TableCell
                                                    className={styles.widthFixed}
                                                />
                                                <TableCell
                                                    className={styles.width6}
                                                    align="left"
                                                >
                                                    Name
                                                </TableCell>
                                                {isAdmin && (
                                                    <TableCell
                                                        className={styles.width4}
                                                        align="right"
                                                    >
                                                        Credits
                                                    </TableCell>
                                                )}
                                                <TableCell
                                                    className={styles.widthFixed}
                                                    align="right"
                                                >
                                                    Qty
                                                </TableCell>
                                                <TableCell
                                                    className={styles.width4}
                                                    align="right"
                                                >
                                                    Time
                                                </TableCell>
                                                <TableCell
                                                    align="left"
                                                    className={styles.width2}
                                                >
                                                    Condition
                                                </TableCell>
                                            </TableRow>
                                        </TableHead>
                                        <TableBody>
                                            {order.hardwareInOrder.map((row) => {
                                                const creditsPerUnit =
                                                    hardware[row.hardware_id]
                                                        ?.credits ?? 0;
                                                const totalCredits =
                                                    row.part_returned_health ===
                                                        "Lost" ||
                                                    row.part_returned_health ===
                                                        "Broken"
                                                        ? 0
                                                        : row.quantity * creditsPerUnit;

                                                return (
                                                    <TableRow key={row.id}>
                                                        <TableCell align="left">
                                                            <img
                                                                className={
                                                                    styles.itemImg
                                                                }
                                                                src={
                                                                    hardware[
                                                                        row.hardware_id
                                                                    ]?.picture ??
                                                                    hardware[
                                                                        row.hardware_id
                                                                    ]?.image_url ??
                                                                    hardwareImagePlaceholder
                                                                }
                                                                alt={
                                                                    hardware[
                                                                        row.hardware_id
                                                                    ]?.name
                                                                }
                                                            />
                                                        </TableCell>
                                                        <TableCell align="left">
                                                            {
                                                                hardware[
                                                                    row.hardware_id
                                                                ]?.name
                                                            }
                                                        </TableCell>
                                                        {isAdmin && (
                                                            <TableCell
                                                                align="right"
                                                                className={
                                                                    styles.creditsRefunded
                                                                }
                                                            >
                                                                {totalCredits}
                                                            </TableCell>
                                                        )}
                                                        <TableCell align="right">
                                                            {row.quantity}
                                                        </TableCell>
                                                        <TableCell
                                                            align="right"
                                                            className={styles.noWrap}
                                                        >
                                                            {row.time}
                                                        </TableCell>
                                                        <TableCell
                                                            align="left"
                                                            className={styles.noWrap}
                                                        >
                                                            {row.part_returned_health}
                                                        </TableCell>
                                                    </TableRow>
                                                );
                                            })}
                                        </TableBody>
                                    </Table>
                                </TableContainer>
                            </div>
                        );
                    })
                ))}
        </Container>
    );
};
