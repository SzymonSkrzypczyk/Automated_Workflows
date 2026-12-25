PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS expected(city TEXT,year INTEGER,PRIMARY KEY(city,year));
CREATE TABLE IF NOT EXISTS inventory(city TEXT,id TEXT,source TEXT,PRIMARY KEY(city,id));
CREATE TABLE IF NOT EXISTS acquisitions(run TEXT,city TEXT,id TEXT,stage TEXT,evidence TEXT);
CREATE TABLE IF NOT EXISTS measurements(attempt TEXT PRIMARY KEY,execution TEXT,result TEXT);
CREATE TABLE IF NOT EXISTS assessments(run TEXT,attempt TEXT REFERENCES measurements,state TEXT,reason TEXT,policy TEXT);
CREATE TABLE IF NOT EXISTS observations(run TEXT,city TEXT,year INTEGER,day TEXT,state TEXT,reason TEXT,attempt TEXT,clear INTEGER,total INTEGER,ndvi REAL,ndbi REAL,mndwi REAL,PRIMARY KEY(run,city,year),FOREIGN KEY(city,year) REFERENCES expected);
CREATE TABLE IF NOT EXISTS comparisons(run TEXT,city TEXT,base INTEGER,target INTEGER,state TEXT,evidence TEXT);
CREATE TABLE IF NOT EXISTS publications(run TEXT PRIMARY KEY,manifest TEXT,created TEXT);
