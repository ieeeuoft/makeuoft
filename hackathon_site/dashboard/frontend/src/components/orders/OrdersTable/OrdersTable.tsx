import React from "react";
import {
    DataGrid,
    GridCallbackDetails,
    GridColDef,
    GridEventListener,
    GridRowParams,
    MuiEvent,
} from "@mui/x-data-grid";
import { ItemsInOrder, Order } from "api/types";
import { format, parseISO } from "date-fns"; // to parse date
import { ThemeProvider } from "@mui/material/styles";
import { dataGridTheme } from "theme";
import { OrderStatusChip } from "components/general/StatusChip/StatusChip";
import styles from "./OrdersTable.module.scss";
import { useHistory } from "react-router-dom";

// magic numbers
const pageSizeOptions = [5, 10, 25]; // items displayed per page
const paginationModel = { pageSize: 25, page: 0 }; // defauly number of rows displayed per page

interface OrdersTableProps {
    ordersData: Order[];
}

export const orderQtyValueGetter = (params: any) => {
    const items = params?.value as ItemsInOrder[] | undefined;
    return Array.isArray(items) ? items.length : 0;
};

const handleEvent = (
    params: GridRowParams, // GridRowParams
    event: MuiEvent<React.MouseEvent<HTMLElement>>, // MuiEvent<React.MouseEvent<HTMLElement>>
    details: GridCallbackDetails,
    navigateCallback: (path: string) => void
) => {
    const path = `/teams/${params.row.team_code}`;
    navigateCallback(path);
};

const OrdersTable = ({ ordersData }: OrdersTableProps) => {
    const history = useHistory();

    const handleDoubleRowClick: GridEventListener<"rowClick"> = (
        params: GridRowParams,
        event: MuiEvent<React.MouseEvent<HTMLElement>>,
        details: GridCallbackDetails
    ) => {
        handleEvent(params, event, details, (path) => {
            history.push(path); // Call the navigateCallback
        });
    };

    const columns: GridColDef[] = [
        { field: "id", headerName: "ID", width: 25, flex: 1, minWidth: 70 },
        {
            field: "created_at",
            headerName: "Time ordered",
            flex: 1,
            minWidth: 130,
            valueFormatter: (params) => {
                const time = params.value as string;
                const date = parseISO(time);
                const formattedTime = format(date, "MMM d, HH:mm");
                return formattedTime;
            },
        },
        { field: "team_id", headerName: "Team ID", flex: 1, minWidth: 100 },
        { field: "team_code", headerName: "Team", flex: 1, minWidth: 100 },
        {
            field: "items",
            headerName: "Order qty",
            flex: 1,
            minWidth: 100,
            valueGetter: orderQtyValueGetter,
        },
        {
            field: "status",
            headerName: "Status",
            minWidth: 190,
            renderCell: (params) => <OrderStatusChip status={params.value} />,
        },
        {
            // show which admin is currently packing this order to prevent double-packing
            field: "packing_admin_name",
            headerName: "Packing admin",
            flex: 1,
            minWidth: 150,
            valueGetter: (params) => params.value || "-",
        },
        { field: "updated_at", headerName: "Updated at" },
        { field: "request", headerName: "Request" },
    ];

    return (
        <ThemeProvider theme={dataGridTheme}>
            <div className={styles.gridWrapper}>
                <DataGrid
                    className={styles.gridContainer}
                    rows={ordersData}
                    columns={columns}
                    autoPageSize={true} // adjusts page size to fit available area
                    pageSizeOptions={pageSizeOptions}
                    columnVisibilityModel={{
                        // hide specific columns
                        updated_at: false,
                        request: false,
                    }}
                    initialState={{
                        pagination: {
                            paginationModel: paginationModel,
                        },
                    }}
                    onRowDoubleClick={handleDoubleRowClick}
                />
            </div>
        </ThemeProvider>
    );
};

export { OrdersTable };
