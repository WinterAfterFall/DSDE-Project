import findspark
findspark.init()

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, split

def clean_data():
    spark = (SparkSession.builder.appName("PingusTest").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    df = spark.read.csv("bangkok_traffy.csv", header=True, inferSchema=True)

    df = df.filter(col("coords").contains(",")) 

    df = df.withColumn("lat", split(col("coords"), ",")[1].cast("double")) \
           .withColumn("lon", split(col("coords"), ",")[0].cast("double"))
    
    df = df.withColumn("starI", col("star").cast("double"))

    df_clean = df.filter((~col("type").rlike(r"\.(jpg|png|jpeg)$")) & 
                        col("type").rlike(r"^\{[ก-๙,\s]+\}$") &
                        col("coords").isNotNull() &
                        col("star").isNotNull() &
                        col("lat").between(13, 14) &
                        col("lon").between(100, 101) &
                        col("ticket_id").isNotNull()
                        )

    pdf = df_clean.toPandas()

    return pdf