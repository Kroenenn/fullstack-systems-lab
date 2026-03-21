from django.db import models


class Route(models.Model):
    name = models.CharField(max_length=100)
    origin = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Stop(models.Model):
    name = models.CharField(max_length=100)
    lat = models.FloatField()
    lon = models.FloatField()
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Schedule(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="schedules")
    stop = models.ForeignKey(Stop, on_delete=models.CASCADE, related_name="schedules")
    departure_time = models.TimeField()
    stop_order = models.PositiveIntegerField()

    class Meta:
        ordering = ["stop_order", "departure_time"]
        unique_together = [("route", "stop", "departure_time")]

    def __str__(self) -> str:
        return f"{self.route} — {self.stop} @ {self.departure_time}"
