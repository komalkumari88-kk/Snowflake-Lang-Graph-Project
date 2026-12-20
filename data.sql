
-- Step 1: Create database
CREATE DATABASE IF NOT EXISTS ECOMMERCE_DB;

-- Step 2: Select database
USE DATABASE ECOMMERCE_DB;

-- Step 3: Create schema
CREATE SCHEMA IF NOT EXISTS SALES;

-- Step 4: Select schema
USE SCHEMA ECOMMERCE_DB.SALES;

-- Step 5: Create orders table
CREATE TABLE IF NOT EXISTS ECOMMERCE_DB.SALES.ORDERS (
    ORDER_ID INT,
    CUSTOMER_NAME VARCHAR(100),
    PRODUCT_NAME VARCHAR(100),
    CITY VARCHAR(50),
    QUANTITY INT,
    PRICE FLOAT
);


SHOW TABLES IN SCHEMA ECOMMERCE_DB.SALES;

INSERT INTO ECOMMERCE_DB.SALES.ORDERS VALUES
(1, 'komal', 'Laptop', 'Bangalore', 1, 55000),
(2, 'Priya', 'Mobile', 'Delhi', 2, 20000),
(3, 'Amit', 'Laptop', 'Pune', 1, 55000),
(4, 'Neha', 'Headphones', 'Bangalore', 3, 2000),
(5, 'Ravi', 'Mobile', 'Delhi', 1, 20000);

SELECT * FROM ECOMMERCE_DB.SALES.ORDERS;