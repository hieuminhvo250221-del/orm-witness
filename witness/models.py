from django.db import models


class Order(models.Model):
    pass


class Line(models.Model):
    order = models.ForeignKey(Order, related_name="lines", on_delete=models.CASCADE)
    priority = models.BooleanField()
    shipped = models.BooleanField()


class Payment(models.Model):
    order = models.ForeignKey(Order, related_name="payments", on_delete=models.CASCADE)
    cents = models.IntegerField()
