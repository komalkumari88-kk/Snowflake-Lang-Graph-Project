-- Virajetech hands-on: ECOMMERCE_DB.SALES
-- WARNING: this replaces CUSTOMERS, PRODUCTS and ORDERS in this schema.
-- You can run it again and again. You will not get double rows.
CREATE DATABASE IF NOT EXISTS ECOMMERCE_DB;
CREATE SCHEMA IF NOT EXISTS ECOMMERCE_DB.SALES;
USE SCHEMA ECOMMERCE_DB.SALES;

CREATE OR REPLACE TABLE CUSTOMERS (
    CUSTOMER_ID INT PRIMARY KEY,
    CUSTOMER_NAME VARCHAR(100),
    EMAIL VARCHAR(100),
    CITY VARCHAR(50),
    STATE VARCHAR(50)
);

CREATE OR REPLACE TABLE PRODUCTS (
    PRODUCT_ID INT PRIMARY KEY,
    PRODUCT_NAME VARCHAR(100),
    CATEGORY VARCHAR(50),
    PRICE FLOAT,
    STOCK_QUANTITY INT
);

CREATE OR REPLACE TABLE ORDERS (
    ORDER_ID INT PRIMARY KEY,
    CUSTOMER_ID INT REFERENCES CUSTOMERS(CUSTOMER_ID),
    PRODUCT_ID INT REFERENCES PRODUCTS(PRODUCT_ID),
    ORDER_DATE DATE,
    QUANTITY INT,
    ORDER_STATUS VARCHAR(20)
);

INSERT INTO CUSTOMERS VALUES
(101, 'Rahul Sharma', 'rahul@example.com', 'Bangalore', 'Karnataka'),
(102, 'Priya Singh', 'priya@example.com', 'Delhi', 'Delhi'),
(103, 'Amit Kumar', 'amit@example.com', 'Pune', 'Maharashtra'),
(104, 'Neha Verma', 'neha@example.com', 'Mumbai', 'Maharashtra'),
(105, 'Ravi Patel', 'ravi@example.com', 'Bangalore', 'Karnataka');

INSERT INTO PRODUCTS VALUES
(201, 'Laptop', 'Electronics', 55000, 20),
(202, 'Mobile', 'Electronics', 20000, 50),
(203, 'Headphones', 'Accessories', 2000, 100),
(204, 'Keyboard', 'Accessories', 1500, 75),
(205, 'Monitor', 'Electronics', 12000, 30),
(206, 'Mouse', 'Accessories', 800, 120);

INSERT INTO ORDERS VALUES
(1001, 101, 201, '2026-12-01', 1, 'Delivered'),
(1002, 102, 202, '2026-12-02', 2, 'Delivered'),
(1003, 103, 203, '2026-12-03', 3, 'Shipped'),
(1004, 104, 204, '2026-12-04', 2, 'Pending'),
(1005, 105, 205, '2026-12-05', 1, 'Delivered'),
(1006, 101, 201, '2026-12-06', 1, 'Delivered'),
(1007, 102, 202, '2026-12-07', 1, 'Shipped'),
(1008, 103, 203, '2026-12-08', 2, 'Delivered'),
(1009, 104, 206, '2026-12-09', 2, 'Pending'),
(1010, 105, 205, '2026-12-10', 1, 'Delivered');

-- The app asks questions on this view. A view is a saved query.
CREATE OR REPLACE VIEW ORDER_DETAILS AS
SELECT O.ORDER_ID, C.CUSTOMER_NAME, P.PRODUCT_NAME, C.CITY,
       O.QUANTITY, P.PRICE, O.ORDER_DATE, O.ORDER_STATUS
FROM ORDERS O
JOIN CUSTOMERS C ON O.CUSTOMER_ID = C.CUSTOMER_ID
JOIN PRODUCTS P ON O.PRODUCT_ID = P.PRODUCT_ID;
