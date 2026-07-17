import factory

from hello.models import AppUser


class AppUserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = AppUser

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@example.com")
    phone_number = "+14155550100"
    first_name = "Test"
    last_name = "User"
    is_active = True
