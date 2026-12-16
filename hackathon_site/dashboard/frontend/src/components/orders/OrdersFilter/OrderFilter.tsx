import Button from "@material-ui/core/Button";
import Checkbox from "@material-ui/core/Checkbox";
import Chip from "@material-ui/core/Chip";
import Divider from "@material-ui/core/Divider";
import FormControlLabel from "@material-ui/core/FormControlLabel";
import FormGroup from "@material-ui/core/FormGroup";
import Paper from "@material-ui/core/Paper";
import Radio from "@material-ui/core/Radio";
import RadioGroup from "@material-ui/core/RadioGroup";
import Typography from "@material-ui/core/Typography";
import { OrderFilters, OrderOrdering, OrderStatus } from "api/types";
import styles from "components/sharedStyles/Filter.module.scss";
import { orderStatusLabel } from "components/general/StatusChip/StatusChip";
import { Field, FieldProps, Formik, FormikValues } from "formik";
import { useDispatch, useSelector } from "react-redux";
import {
    adminOrderFiltersSelector,
    adminOrderNumStatusesSelector,
    clearFilters,
    getOrderStatusCounts,
    getOrdersWithFilters,
    setFilters,
} from "slices/order/adminOrderSlice";

export type OrderByOptions = {
    value: OrderOrdering;
    label: string;
}[];

type StatusCategories = [
    {
        status: OrderStatus;
        numOrders: number;
    }
];

const orderByOptions: OrderByOptions = [
    { value: "", label: "Default" },
    { value: "created_at", label: "Oldest first" },
    { value: "-created_at", label: "Newest first" },
];

const RadioOrderBy = ({ field, options }: FieldProps & { options: OrderByOptions }) => (
    <RadioGroup {...field} name={field.name}>
        {options.map((item, i) => (
            <FormControlLabel
                name={field.name}
                value={item.value}
                label={item.label}
                data-testid={item.label}
                control={<Radio color="primary" />}
                checked={field.value === item.value}
                key={i}
            />
        ))}
    </RadioGroup>
);

const OrderFilter = ({ handleReset, handleSubmit }: FormikValues) => {
    const CheckboxCategory = ({
        field,
        options,
    }: FieldProps & { options: StatusCategories }) => (
        <FormGroup {...field}>
            {options.map((item, i) => (
                <div className={styles.filterCategory} key={i}>
                    <FormControlLabel
                        name={field.name}
                        data-testid={item.status}
                        value={item.status}
                        control={<Checkbox color="primary" />}
                        label={orderStatusLabel(item.status)}
                        checked={
                            field.value ? field.value.includes(item.status) : false
                        }
                    />
                    {typeof item.numOrders === "number" && (
                        <Chip
                            size="small"
                            label={item.numOrders}
                            className={styles.filterCategoryChip}
                        />
                    )}
                </div>
            ))}
        </FormGroup>
    );

    const numStatuses = useSelector(adminOrderNumStatusesSelector);

    const statusCategories = [
        {
            status: "Submitted",
            numOrders: numStatuses["Submitted"],
        },
        {
            // new status to show orders currently being packed
            status: "In Progress",
            numOrders: numStatuses["In Progress"],
        },
        {
            status: "Ready for Pickup",
            numOrders: numStatuses["Ready for Pickup"],
        },
        {
            status: "Picked Up",
            numOrders: numStatuses["Picked Up"],
        },
        {
            status: "Cancelled",
            numOrders: numStatuses["Cancelled"],
        },
        {
            status: "Returned",
            numOrders: numStatuses["Returned"],
        },
    ];

    return (
        <div className={styles.filter}>
            <Paper elevation={2} className={styles.filterPaper}>
                <form onReset={handleReset} onSubmit={handleSubmit}>
                    <fieldset>
                        <legend>
                            <Typography variant="h3">Order by</Typography>
                        </legend>
                        <Field
                            name="ordering"
                            component={RadioOrderBy}
                            options={orderByOptions}
                        />
                    </fieldset>
                    <Divider
                        className={styles.filterDivider}
                        data-testid="orderFilterDivider"
                    />
                    <fieldset>
                        <legend>
                            <Typography variant="h3">Status</Typography>
                        </legend>
                        <Field
                            name="status"
                            component={CheckboxCategory}
                            options={statusCategories}
                        />
                    </fieldset>
                </form>
            </Paper>
            <div className={styles.filterBtns}>
                <Button type="reset" onClick={handleReset} data-testid="clear-button">
                    Clear all
                </Button>
                <Button
                    type="submit"
                    onClick={handleSubmit}
                    color="primary"
                    variant="contained"
                    fullWidth={true}
                    className={styles.filterBtnsApply}
                    disableElevation
                    data-testid="apply-button"
                >
                    Apply
                </Button>
            </div>
        </div>
    );
};

export const EnhancedOrderFilter = () => {
    const dispatch = useDispatch();
    const savedFilters = useSelector(adminOrderFiltersSelector); // Filter Bug Fix

    const handleSubmit = ({ ordering, status }: OrderFilters) => {
        const limit = 1000;
        const filters: OrderFilters = {
            ordering,
            status,
            limit,
        };
        dispatch(setFilters(filters));
        dispatch(getOrdersWithFilters());
    };

    const handleReset = () => {
        dispatch(clearFilters({ saveSearch: true }));
        dispatch(getOrderStatusCounts());
        dispatch(getOrdersWithFilters());
    };

    return (
        <Formik
            initialValues={{
                // ordering: "",
                // status: [],
                // limit: 1000,
                ordering: savedFilters.ordering ?? "",
                status: savedFilters.status ?? [],
                limit: savedFilters.limit ?? 1000,
            }}
            onSubmit={handleSubmit}
            onReset={handleReset}
            validateOnBlur={false}
            validateOnChange={false}
        >
            {(formikProps) => <OrderFilter {...formikProps} />}
        </Formik>
    );
};

export default EnhancedOrderFilter;
